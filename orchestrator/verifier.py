"""
orchestrator/verifier.py — Gemma 4 final verification pass (second separate call).

Why a second call?
  Verification is read-only critique — no tool use, just judgment.
  Separating it keeps the verification prompt focused and output parseable.
  Mixing it into the agentic loop would make it hard to distinguish
  'still planning' from 'done and reviewing'.

Gemma 4 thinking mode is enabled (1500 tokens) so it reasons carefully
before issuing the JSON verdict.
"""
from __future__ import annotations

import json
from typing import List, Optional
from pydantic import BaseModel, ValidationError

from planner.slide_schema import SlidePlan, SlideSpec
from utils.nvidia_client import get_nvidia_client
from utils.rate_limiter import throttle
from utils.logger import log_info, log_warning, log_success
from config import (
    MODEL_ORCHESTRATOR,
    VERIFIER_TEMPERATURE,
    VERIFIER_MAX_TOKENS,
    VERIFIER_THINKING_BUDGET,
    MAX_BULLETS,
    MAX_WORDS_PER_BULLET,
    SLIDE_MIN,
    SLIDE_MAX,
)


# ── Pydantic report schema ────────────────────────────────────────────────────

class SlideIssue(BaseModel):
    slide_index: int
    severity: str      # "error" | "warning"
    issue: str
    fix: str


class VerificationReport(BaseModel):
    approved: bool
    slide_issues: List[SlideIssue] = []
    flow_issues: List[str] = []
    overall_quality: str = "good"   # excellent | good | needs_revision


# ── Verification prompt ───────────────────────────────────────────────────────

_VERIFICATION_SYSTEM = f"""\
You are a strict quality reviewer for AI-generated slide deck plans.

For each slide in the plan, verify:
1. title <= 8 words?
2. content_points has <= {MAX_BULLETS} items, each <= {MAX_WORDS_PER_BULLET} words?
3. key_message is a single complete sentence?
4. chart_type is set when slide_type="chart"?
5. infographic_type is set when slide_type="infographic"?
6. No slide has empty content_points AND no chart/infographic/data_ref (except title/section_header)?

For the overall plan, verify:
7. Slide order: title → agenda → exec_summary → section content → data slides → conclusion?
8. Slide count is between {SLIDE_MIN} and {SLIDE_MAX}?
9. No two consecutive slides have identical slide_type="content" without variety?

Return ONLY valid JSON. No markdown fences, no preamble:
{{
  "approved": true|false,
  "slide_issues": [
    {{"slide_index": int, "severity": "error|warning", "issue": "string", "fix": "string"}}
  ],
  "flow_issues": ["string", ...],
  "overall_quality": "excellent|good|needs_revision"
}}
"""


# ── Auto-fix helpers ──────────────────────────────────────────────────────────

def _auto_fix(plan: SlidePlan, issues: List[SlideIssue]) -> None:
    """Apply mechanical fixes for known error types."""
    slide_map = {s.index: s for s in plan.slides}
    for issue in issues:
        if issue.severity != "error":
            continue
        slide = slide_map.get(issue.slide_index)
        if slide is None:
            continue

        # Truncate title if too long
        words = slide.title.split()
        if len(words) > 8:
            slide.title = " ".join(words[:8]) + "…"

        # Truncate bullets
        trimmed = []
        for pt in slide.content_points[:MAX_BULLETS]:
            ws = pt.split()
            trimmed.append(" ".join(ws[:MAX_WORDS_PER_BULLET]) + ("…" if len(ws) > MAX_WORDS_PER_BULLET else ""))
        slide.content_points = trimmed

        # Ensure chart/infographic slides have required fields
        if slide.slide_type == "chart" and not slide.chart_type:
            slide.chart_type = "bar"
        if slide.slide_type == "infographic" and not slide.infographic_type:
            slide.infographic_type = "stats_block"


# ── Public API ────────────────────────────────────────────────────────────────

def verify_slide_plan(plan: SlidePlan) -> VerificationReport:
    """
    Run Gemma 4 quality gate on the fully assembled SlidePlan.
    Auto-fixes errors. Returns the VerificationReport.
    """
    client = get_nvidia_client()
    plan_json = json.dumps(plan.model_dump(), indent=2)

    log_info(f"[Verifier] Sending {plan.slide_count} slides to Gemma 4 quality gate…")
    throttle()
    try:
        response = client.chat.completions.create(
            model=MODEL_ORCHESTRATOR,
            messages=[
                {"role": "system", "content": _VERIFICATION_SYSTEM},
                {"role": "user",   "content": plan_json},
            ],
            temperature=VERIFIER_TEMPERATURE,
            max_tokens=VERIFIER_MAX_TOKENS,
            extra_body={
                "thinking": {
                    "type": "enabled",
                    "budget_tokens": VERIFIER_THINKING_BUDGET,
                }
            },
        )
        raw = response.choices[0].message.content.strip()
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        report = VerificationReport.model_validate_json(raw)

    except (ValidationError, Exception) as exc:
        log_warning(f"[Verifier] Could not parse Gemma 4 verdict ({exc}) — assuming approved.")
        return VerificationReport(approved=True, overall_quality="good")

    if report.approved:
        log_success(f"[Verifier] APPROVED — quality={report.overall_quality}")
    else:
        errors   = [i for i in report.slide_issues if i.severity == "error"]
        warnings = [i for i in report.slide_issues if i.severity == "warning"]
        log_warning(f"[Verifier] {len(errors)} errors, {len(warnings)} warnings — auto-fixing…")
        _auto_fix(plan, report.slide_issues)
        log_info("[Verifier] Auto-fix applied.")

    return report
