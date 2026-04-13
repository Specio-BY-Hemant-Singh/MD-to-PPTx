"""
builder/slide_types/content_slide.py — Rich content slide with infographic-first logic.

Per Guidelines:
  "Before placing text, ask 'Can this be visualized?'
   If YES → convert to diagram/flow/structured blocks.
   If NO  → keep text minimal (max 6–8 lines)"

Decision tree:
  1. Mini-chart available (from asset pipeline) → bullets LEFT + chart RIGHT
  2. ≥3 numeric facts in bullets → stats_block infographic
  3. Keywords: phase/step/stage/→ in 3+ bullets → note to use process_flow
  4. Title contains compare/vs → note to use comparison layout
  5. Otherwise → clean 2-column or single-column bullets (max 6)
"""
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN

from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import (
    add_title, add_key_message_bar,
    add_styled_bullets, add_two_column_bullets,
    add_picture_safe, set_notes, LAYOUT_RULES,
    FONT_BODY, FONT_TITLE,
)

import re

_SEQUENTIAL_KW = re.compile(
    r'\b(phase|step|stage|then|next|after|first|second|third|finally|→)\b',
    re.IGNORECASE
)
_NUMERIC_KW = re.compile(r'\b\d[\d,.]*\s*(%|bn|billion|mn|million|k\b|x\b|bps|usd|\$|€|£)', re.IGNORECASE)


def _count_numeric_facts(points: list) -> int:
    return sum(1 for p in points if _NUMERIC_KW.search(p))


def _is_sequential(points: list) -> bool:
    matches = sum(1 for p in points if _SEQUENTIAL_KW.search(p))
    return matches >= max(2, len(points) // 2)


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title, spec.subtitle)
    add_key_message_bar(slide, spec.key_message)

    points = spec.content_points or []
    # Trim to max 6 bullets per Guidelines ("max 6–8 lines")
    points = points[:6]

    rules  = LAYOUT_RULES
    margin = rules["left_margin"]
    top    = rules["content_top"]
    sw     = rules["slide_width"]

    # ── Priority 1: Mini-chart from asset pipeline ───────────────────────────
    mini_key  = f"mini_{spec.index}"
    mini_path = (assets.get("charts") or {}).get(mini_key)

    if mini_path and points:
        bullet_w = sw * 0.52 - margin
        chart_w  = sw * 0.44
        chart_l  = margin + bullet_w + Inches(0.12)
        add_styled_bullets(slide, points,
                           override_width=bullet_w,
                           override_left=margin)
        add_picture_safe(slide, mini_path,
                         left=chart_l, top=top,
                         width=chart_w, height=Inches(4.0))
        set_notes(slide, spec.speaker_notes)
        return

    # ── Priority 2: Bars infographic (proportion data from section) ──────────
    bars_key  = f"bars_{_slugify(spec.title)}"
    bars_path = (assets.get("infographics") or {}).get(bars_key)
    if bars_path and _count_numeric_facts(points) >= 2:
        bullet_w = sw * 0.48 - margin
        chart_w  = sw * 0.48
        chart_l  = margin + bullet_w + Inches(0.12)
        add_styled_bullets(slide, points[:4],
                           override_width=bullet_w,
                           override_left=margin)
        add_picture_safe(slide, bars_path,
                         left=chart_l, top=top,
                         width=chart_w, height=Inches(4.2))
        set_notes(slide, spec.speaker_notes)
        return

    # ── Priority 3: Two-column layout for longer bullet lists ────────────────
    if spec.layout_hint == "two_column" and len(points) > 3:
        add_two_column_bullets(slide, points)
    else:
        # Standard single-column bullets
        add_styled_bullets(slide, points)

    set_notes(slide, spec.speaker_notes)


def _slugify(text: str) -> str:
    """Replicate the pipeline's _safe() logic for key matching."""
    import re as _re
    return _re.sub(r'[^\w\-]', '_', text)[:40]
