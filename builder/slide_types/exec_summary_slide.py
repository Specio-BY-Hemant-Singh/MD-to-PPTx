"""
builder/slide_types/exec_summary_slide.py

Executive summary: numbers MUST be visually dominant (per Common Mistakes guide).
Layout:
  - If stats + KPI row available → full visual right panel (no text-heavy left)
  - If only stats → left bullets + right stats block
  - If no stats → full-width bullets
"""
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN

from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import (
    add_title, add_key_message_bar, add_styled_bullets,
    add_picture_safe, set_notes, LAYOUT_RULES
)


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title, spec.subtitle)
    add_key_message_bar(slide, spec.key_message)

    infographics = assets.get("infographics") or {}
    stats_path   = infographics.get("exec_stats")
    kpi_path     = infographics.get("kpi_row")

    rules       = LAYOUT_RULES
    margin      = rules["left_margin"]
    top         = rules["content_top"]
    sw          = rules["slide_width"]
    content_h   = rules["content_height"]

    points = (spec.content_points or [])[:5]

    if stats_path and kpi_path and points:
        # ── Layout: bullets LEFT (50%) + KPI column RIGHT (47%) ──────────────
        half = sw * 0.50 - margin
        right_x = margin + half + Inches(0.15)
        right_w = sw - right_x - Inches(0.3)

        add_styled_bullets(slide, points,
                           override_left=margin,
                           override_width=half)

        # KPI row at top-right
        add_picture_safe(slide, kpi_path,
                         left=right_x, top=top,
                         width=right_w, height=Inches(1.8))

        # Stats block below KPI row
        add_picture_safe(slide, stats_path,
                         left=right_x, top=top + Inches(1.95),
                         width=right_w, height=Inches(2.8))

    elif stats_path and points:
        half = sw * 0.52 - margin
        chart_x = margin + half + Inches(0.15)
        chart_w = sw - chart_x - Inches(0.3)
        add_styled_bullets(slide, points,
                           override_left=margin,
                           override_width=half)
        add_picture_safe(slide, stats_path,
                         left=chart_x, top=top,
                         width=chart_w, height=Inches(4.2))

    elif stats_path:
        # Full-width stats block — no bullets
        add_picture_safe(slide, stats_path,
                         left=margin, top=top,
                         width=sw - 2 * margin,
                         height=Inches(4.5))

    else:
        # Fallback: standard bullets
        add_styled_bullets(slide, points)

    set_notes(slide, spec.speaker_notes)
