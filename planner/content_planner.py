"""
planner/content_planner.py — Rule-based fallback planner.

Used when NVIDIA_API_KEY is not set or the Gemma 4 orchestrator fails.
Produces a deterministic, schema-valid SlidePlan without any API calls.
"""
from __future__ import annotations

from typing import Optional

from config import SLIDE_MIN, SLIDE_MAX
from parser.md_parser import ParsedDocument
from planner.slide_schema import SlidePlan, SlideSpec
from utils.logger import log_warning


def compute_target_slide_count(doc: ParsedDocument) -> int:
    base = 10
    base += max(0, (len(doc.sections) - 3) // 3)
    if doc.all_tables or doc.all_numeric_data:
        base += 1
    return min(base, SLIDE_MAX)


def plan_slides_fallback(doc: ParsedDocument, target: int) -> SlidePlan:
    """
    Rule-based slide planner — no LLM required.
    Produces a complete, valid SlidePlan from the ParsedDocument structure alone.
    """
    log_warning("Using rule-based fallback planner (no NVIDIA_API_KEY).")
    slides: list[SlideSpec] = []

    # Slide 1: Title
    slides.append(SlideSpec(
        index=1, slide_type="title",
        title=doc.title[:60], subtitle=doc.subtitle[:80] if doc.subtitle else "",
        key_message="Overview of key findings and insights.",
        speaker_notes="Welcome. This presentation covers the key findings of the document.",
    ))

    # Slide 2: Agenda
    agenda_points = [s.title for s in doc.sections[:6]]
    slides.append(SlideSpec(
        index=2, slide_type="agenda",
        title="Agenda",
        key_message="Topics covered in this presentation.",
        content_points=agenda_points,
        layout_hint="icon_grid",
        speaker_notes="Here is what we will cover today.",
    ))

    # Slide 3: Executive Summary
    summary_pts = [
        p.strip()[:60]
        for p in doc.executive_summary.split('\n') if p.strip()
    ][:4] or ["Key insights from the document."]
    slides.append(SlideSpec(
        index=3, slide_type="exec_summary",
        title="Executive Summary",
        key_message=doc.executive_summary[:100].replace('\n', ' ') or "Key document insights.",
        content_points=summary_pts,
        infographic_type="stats_block" if doc.all_numeric_data else None,
        speaker_notes=doc.executive_summary[:300],
    ))

    # Section content slides
    idx = 4
    max_content = target - 3  # reserve 1 for chart + 1 for conclusion
    for sec in doc.sections[:max_content]:
        bullets = []
        if sec.lists:
            bullets = [item[:60] for item in sec.lists[0][:5]]
        elif sec.content:
            bullets = [
                line.strip()[:60]
                for line in sec.content.splitlines()
                if line.strip() and not line.startswith('#')
            ][:5]
        if not bullets:
            bullets = ["See full document for details."]

        slides.append(SlideSpec(
            index=idx,
            slide_type="content",
            title=sec.title[:60],
            key_message=(sec.content[:80].replace('\n', ' ') or sec.title) + ".",
            content_points=bullets,
            speaker_notes=sec.content[:300],
        ))
        idx += 1
        if idx >= target:
            break

    # Chart slide if data available
    if doc.all_tables and idx <= target - 1:
        t = doc.all_tables[0]
        slides.append(SlideSpec(
            index=idx, slide_type="chart",
            title=f"Data: {t.title}"[:60],
            key_message="Key data points visualised.",
            chart_type="bar",
            data_ref=t.title,
            layout_hint="blank",
            speaker_notes="Refer to the chart for key data.",
        ))
        idx += 1

    # Conclusion
    slides.append(SlideSpec(
        index=idx, slide_type="conclusion",
        title="Key Takeaways",
        key_message="Strategic recommendations and next steps.",
        content_points=[s.title[:50] for s in doc.sections[:5]],
        speaker_notes="Thank you. These are the main takeaways.",
    ))

    # Pad to minimum
    while len(slides) < SLIDE_MIN:
        extra_idx = len(slides) + 1
        slides.append(SlideSpec(
            index=extra_idx, slide_type="content",
            title=f"Additional Insights",
            key_message="Further analysis available on request.",
            content_points=["See full document for additional detail."],
            speaker_notes="",
        ))

    # Re-index
    for i, s in enumerate(slides, start=1):
        s.index = i

    return SlidePlan(slide_count=len(slides), slides=slides)
