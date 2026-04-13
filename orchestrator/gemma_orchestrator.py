"""
orchestrator/gemma_orchestrator.py — Gemma 4 agentic loop + specialist dispatcher.

Gemma 4 (google/gemma-4-31b-it) is the central nervous system of the pipeline.

Benchmark rationale:
  τ²-bench Agentic Tool Use: 86.4%  (the defining metric for an orchestrator)
  AIME 2026 (math reasoning):  89.2%
  GPQA Diamond (PhD science):  84.3%
  Codeforces ELO:           2,150
  Native function calling via dedicated special tokens (<|tool|>, <|tool_call|>)
  Thinking mode: 2000 reasoning tokens before each decision
  256K context window — fits entire doc + all intermediate outputs

Gemma 4's role: generates prompts for specialists, validates their outputs,
retries with repaired prompts, assembles the final SlidePlan.
"""
from __future__ import annotations

import json
from typing import Optional

from pydantic import ValidationError

from parser.md_parser import ParsedDocument
from planner.slide_schema import SlidePlan
from orchestrator.tools import TOOLS
from orchestrator.prompt_builder import build_doc_context
from specialists.embedder import embed_and_deduplicate
from specialists.reranker import rerank_with_nemotron
from specialists.extractor import extract_with_nemotron_super
from specialists.summarizer import summarize_sections
from utils.nvidia_client import get_nvidia_client
from utils.rate_limiter import throttle
from utils.logger import log_info, log_warning, log_error
from utils.exa_client import exa_enrich, reset_call_counter
from builder.template_designer import design_template, detect_domain
from config import (
    MODEL_ORCHESTRATOR,
    ORCHESTRATOR_TEMPERATURE,
    ORCHESTRATOR_MAX_TOKENS,
    ORCHESTRATOR_THINKING_BUDGET,
    SLIDE_MIN, SLIDE_MAX,
    NVIDIA_API_KEY,
)


# ── System prompt ────────────────────────────────────────────────────────────

ORCHESTRATOR_SYSTEM = f"""\
You are the master orchestrator for an automated presentation generation system.
You have access to seven specialist tools. Your job:

0. FIRST: Call design_template to generate the custom slide theme.
   Detect domain from the document title/content, choose tone.
   This MUST be your first tool call.

1. Call embed_sections with ALL section IDs. Set dedup_threshold based on doc repetitiveness.
2. Call rerank_sections on the deduplicated list. Write a SPECIFIC, domain-aware query.
3. For numeric/table sections: call extract_structured_data with a precise extraction_hint.
4. For up to 5 high-value sections with unverified claims or market figures:
   call exa_enrich_section to fetch current web context (FREE TIER — conserve calls!).
   Only enrich must_have sections with specific statistics or market data.
5. For every remaining section: call summarize_section. Set bullet_count=5 (must_have), 4 (include), 3 (optional).
   If exa_enrich_section returned context for a section, include it in the emphasis field.
6. Once all specialists return, call finalize_slide_plan with the complete SlidePlan.

SlidePlan JSON schema:
{{
  "slide_count": int ({SLIDE_MIN}–{SLIDE_MAX}),
  "slides": [
    {{
      "index": int,
      "slide_type": "title|agenda|exec_summary|section_header|content|chart|table|infographic|conclusion",
      "title": "string (max 8 words)",
      "subtitle": "string (max 12 words, optional)",
      "key_message": "string (1 complete sentence — the single takeaway)",
      "content_points": ["string (max 12 words each)"],
      "data_ref": "string|null",
      "chart_type": "bar|pie|line|area|null",
      "infographic_type": "process_flow|timeline|comparison|stats_block|null",
      "layout_hint": "full_width|two_column|icon_grid|data_heavy|section_header",
      "speaker_notes": "string"
    }}
  ]
}}

Slide order: title → agenda → exec_summary → section content → data slides → conclusion.
Think carefully about narrative arc — this should read as a coherent story, not a document dump.
"""


# ── Tool dispatcher ──────────────────────────────────────────────────────────

def dispatch_tool(fn_name: str, fn_args: dict, doc: ParsedDocument,
                  extraction_cache: dict, bullet_cache: dict,
                  pending_summarize: list) -> dict:
    """
    Routes Gemma 4's tool calls to the correct specialist.
    Results are returned to Gemma 4 as tool response messages.
    """
    if fn_name == "embed_sections":
        section_ids = fn_args["section_ids"]
        threshold   = float(fn_args.get("dedup_threshold", 0.88))
        sections    = [doc.get_section(sid) for sid in section_ids
                       if doc.get_section(sid) is not None]
        kept = embed_and_deduplicate(sections, threshold)
        return {
            "kept_section_ids": [s.id for s in kept],
            "dropped_count": len(sections) - len(kept),
        }

    if fn_name == "rerank_sections":
        section_ids = fn_args["section_ids"]
        query       = fn_args["query"]
        sections    = [doc.get_section(sid) for sid in section_ids
                       if doc.get_section(sid) is not None]
        scored = rerank_with_nemotron(sections, query)
        return {
            "scored_sections": [
                {"id": s.section.id, "importance": s.importance, "score": round(s.score, 4)}
                for s in scored
            ]
        }

    if fn_name == "extract_structured_data":
        sid     = fn_args["section_id"]
        hint    = fn_args["extraction_hint"]
        section = doc.get_section(sid)
        if section is None:
            return {"error": f"section_id '{sid}' not found"}
        data = extract_with_nemotron_super(section, hint)
        if data:
            result = data.model_dump()
            extraction_cache[sid] = data
            return result
        return {"error": "no_structured_data"}

    if fn_name == "summarize_section":
        sid = fn_args["section_id"]
        section = doc.get_section(sid)
        if section is None:
            return {"error": f"section_id '{sid}' not found"}
        # Queue for batch parallel summarization
        pending_summarize.append({
            "section":      section,
            "bullet_count": int(fn_args.get("bullet_count", 4)),
            "emphasis":     fn_args.get("emphasis", "key findings"),
        })
        return {"status": "queued", "section_id": sid}

    if fn_name == "exa_enrich_section":
        sid        = fn_args["section_id"]
        query      = fn_args["query"]
        max_res    = int(fn_args.get("max_results", 2))
        ctx = exa_enrich(query=query, section_id=sid, max_results=max_res)
        # Store enrichment context so summarize_section can use it
        extraction_cache[f"__exa_{sid}"] = ctx
        return {
            "status": "ok",
            "section_id": sid,
            "snippets": [s.as_context_text() for s in ctx.snippets],
        }

    if fn_name == "design_template":
        domain  = fn_args.get("domain", "default")
        tone    = fn_args.get("tone", "professional")
        hint    = fn_args.get("palette_hint")
        theme   = design_template(domain=domain, tone=tone, palette_hint=hint)
        # Store theme in extraction_cache so pipeline.py can retrieve it
        extraction_cache["__template_theme"] = theme
        return {
            "status": "ok",
            "domain": domain,
            "tone": tone,
            "primary": theme.palette["primary"],
            "accent": theme.palette["accent"],
        }

    if fn_name == "finalize_slide_plan":
        return fn_args   # passed straight through — Gemma 4 assembled this

    raise ValueError(f"Unknown tool: {fn_name!r}")



# ── Plan normalizer (handles known Gemma 4 quirks) ──────────────────────────

import re as _re

def _normalize_slide_plan(plan: dict) -> dict:
    """
    Fix common Gemma 4 output quirks before Pydantic validation:
    1. Quoted key names like '"slide_count"' → 'slide_count'
    2. Missing slide_count → auto-computed from len(slides)
    3. Strip trailing <|...|> special tokens from string fields
    4. Ensure slide_count is an int
    """
    if not isinstance(plan, dict):
        return plan

    # 1. Unquote any keys that Gemma 4 wrapped in extra quotes
    clean: dict = {}
    for k, v in plan.items():
        clean_key = k.strip('"').strip("'")
        clean[clean_key] = v

    # 2. Auto-inject slide_count if missing
    slides = clean.get("slides", [])
    if "slide_count" not in clean and slides:
        clean["slide_count"] = len(slides)

    # 3. Ensure slide_count is int
    if "slide_count" in clean:
        try:
            clean["slide_count"] = int(clean["slide_count"])
        except (TypeError, ValueError):
            clean["slide_count"] = len(slides)

    # 4. Strip special tokens from slide string fields
    _tok_re = _re.compile(r'<\|[^|]*\|>')
    def _clean_str(s):
        return _tok_re.sub("", s).strip() if isinstance(s, str) else s

    for slide in slides:
        if isinstance(slide, dict):
            for field in ("title", "subtitle", "key_message", "speaker_notes"):
                if field in slide:
                    slide[field] = _clean_str(slide[field])
            if isinstance(slide.get("content_points"), list):
                slide["content_points"] = [_clean_str(p) for p in slide["content_points"]]

    return clean


# ── Main orchestrator loop ────────────────────────────────────────────────────

def run_orchestrator(doc: ParsedDocument,
                     target_slides: Optional[int] = None) -> SlidePlan:
    """
    Run Gemma 4's agentic loop.
    Returns a validated SlidePlan or raises RuntimeError if the loop ends
    without calling finalize_slide_plan.
    """
    if not NVIDIA_API_KEY:
        raise RuntimeError(
            "NVIDIA_API_KEY is not set — cannot run Gemma 4 orchestrator."
        )

    client = get_nvidia_client()
    section_ids = doc.all_section_ids()
    log_info(f"[Orchestrator] Starting Gemma 4 loop | {len(section_ids)} sections | "
             f"target≈{target_slides or 'auto'} slides")

    # Reset Exa call counter for this document run
    reset_call_counter()

    extraction_cache: dict = {}
    bullet_cache:     dict = {}
    pending_summarize: list = []

    messages = [
        {"role": "system", "content": ORCHESTRATOR_SYSTEM},
        {"role": "user",   "content": build_doc_context(doc)},
    ]

    MAX_ITERATIONS = 40   # safety cap

    for iteration in range(MAX_ITERATIONS):
        throttle()
        response = client.chat.completions.create(
            model=MODEL_ORCHESTRATOR,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=ORCHESTRATOR_TEMPERATURE,
            max_tokens=ORCHESTRATOR_MAX_TOKENS,
            extra_body={
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": ORCHESTRATOR_THINKING_BUDGET
                }
            },
        )

        choice = response.choices[0]
        log_info(f"  [Orch iter {iteration+1}] finish_reason={choice.finish_reason}")

        # Model finished with no more tool calls
        if choice.finish_reason == "stop":
            break

        tool_calls = getattr(choice.message, "tool_calls", None)
        if not tool_calls:
            break

        messages.append(choice.message)

        for tc in tool_calls:
            fn_name = tc.function.name
            fn_args = json.loads(tc.function.arguments)
            log_info(f"    Tool call: {fn_name}({list(fn_args.keys())})")

            # flush pending summaries before finalize
            if fn_name == "finalize_slide_plan" and pending_summarize:
                log_info(f"  [Summarizer] Flushing {len(pending_summarize)} queued summaries…")
                bullet_cache.update(summarize_sections(pending_summarize))
                pending_summarize.clear()

            result = dispatch_tool(fn_name, fn_args, doc,
                                   extraction_cache, bullet_cache, pending_summarize)

            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result),
            })

            if fn_name == "finalize_slide_plan":
                try:
                    raw_plan = _normalize_slide_plan(fn_args.get("slide_plan", fn_args))
                    plan = SlidePlan.model_validate(raw_plan)
                    assert SLIDE_MIN <= plan.slide_count <= SLIDE_MAX, \
                        f"slide_count {plan.slide_count} out of [{SLIDE_MIN},{SLIDE_MAX}]"
                    log_info(f"[Orchestrator] Plan finalised: {plan.slide_count} slides")
                    # Return plan + theme (theme may be None if design_template wasn't called)
                    theme = extraction_cache.get("__template_theme")
                    if theme is None:
                        # Fallback: auto-detect domain and generate default theme
                        auto_domain = detect_domain(doc.title, doc.sections[0].content[:500]
                                                    if doc.sections else "")
                        theme = design_template(domain=auto_domain, tone="professional")
                        log_info(f"  [TemplateDesigner] Auto-generated fallback theme: {auto_domain}")
                    return plan, theme
                except (ValidationError, AssertionError) as exc:
                    log_warning(f"[Orchestrator] Plan validation failed: {exc} — retrying…")
                    messages.append({
                        "role": "user",
                        "content": (
                            f"The slide plan you provided failed validation: {exc}. "
                            f"Fix it and call finalize_slide_plan again with a valid plan "
                            f"containing exactly {target_slides or SLIDE_MIN}–{SLIDE_MAX} slides. "
                            f"IMPORTANT: slide_count must be a plain integer field, not quoted."
                        ),
                    })

    raise RuntimeError(
        "Gemma 4 orchestrator ended without calling finalize_slide_plan."
    )
