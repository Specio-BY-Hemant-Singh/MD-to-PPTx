"""
specialists/summarizer.py — Async parallel summarization via meta/llama-3.1-70b-instruct.

Benchmark:  Top MT-Bench 70B | AlpacaEval 2 | ideal speed/quality for parallel compression.
Why chosen: 70B is the optimal size: fast enough for 6 concurrent calls, capable enough
            to compress long sections without losing critical data points.
            Gemma 4 passes an `emphasis` per section — prevents generic summaries.
            All sections are summarized simultaneously via asyncio.gather.
"""
from __future__ import annotations

import asyncio
from typing import Dict, List

from parser.md_parser import Section
from utils.nvidia_client import get_async_nvidia_client
from utils.logger import log_info, log_warning
from config import MODEL_SUMMARIZER, SUMMARIZER_TEMPERATURE, SUMMARIZER_CONCURRENCY


# ── Prompt ─────────────────────────────────────────────────────────────────────

_SUMMARIZE_PROMPT = """\
Summarize into exactly {bullet_count} slide bullets.
Focus on: {emphasis}
Rules:
- Each bullet max 12 words
- Start with an action verb or a key metric
- Preserve all numbers exactly as they appear in the text
- Do NOT add filler phrases like "This section discusses" or "It is important to note"
Return ONLY the bullets, one per line, no prefix characters (no dashes, no numbers).

Section: {title}
{content}"""


# ── Core async function ────────────────────────────────────────────────────────

async def _summarize_one(section: Section,
                          bullet_count: int,
                          emphasis: str,
                          client,
                          sem: asyncio.Semaphore) -> List[str]:
    """Summarize a single section. Guarded by a semaphore."""
    async with sem:
        prompt = _SUMMARIZE_PROMPT.format(
            bullet_count=bullet_count,
            emphasis=emphasis,
            title=section.title,
            content=section.content[:3000],
        )
        try:
            response = await client.chat.completions.create(
                model=MODEL_SUMMARIZER,
                messages=[{"role": "user", "content": prompt}],
                temperature=SUMMARIZER_TEMPERATURE,
                max_tokens=300,
            )
            raw = response.choices[0].message.content.strip()
            bullets = [b.strip(" -•\t") for b in raw.splitlines() if b.strip()]
            return bullets[:bullet_count]
        except Exception as exc:
            log_warning(f"  [Summarizer] Failed on '{section.title}': {exc}")
            return [section.content[:80].replace("\n", " ")]


# ── Public API ─────────────────────────────────────────────────────────────────

def summarize_sections(specs: List[Dict]) -> Dict[str, List[str]]:
    """
    specs: list of {"section": Section, "bullet_count": int, "emphasis": str}
    Returns: {section.id: [bullets]}
    Runs all calls in parallel (max SUMMARIZER_CONCURRENCY concurrent).
    """
    log_info(f"  [Summarizer] Summarizing {len(specs)} sections in parallel "
             f"(concurrency={SUMMARIZER_CONCURRENCY}) via {MODEL_SUMMARIZER}")

    async def _run_all():
        client = get_async_nvidia_client()
        sem = asyncio.Semaphore(SUMMARIZER_CONCURRENCY)
        tasks = [
            _summarize_one(
                s["section"], s["bullet_count"], s["emphasis"], client, sem
            )
            for s in specs
        ]
        return await asyncio.gather(*tasks)

    results = asyncio.run(_run_all())
    return {spec["section"].id: bullets
            for spec, bullets in zip(specs, results)}
