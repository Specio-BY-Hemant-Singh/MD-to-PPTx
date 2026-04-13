"""builder/slide_types/chart_slide.py"""
from pptx.util import Inches

from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import (
    add_title, add_caption, add_key_message_bar, set_notes,
    LAYOUT_RULES, add_styled_bullets
)


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title)
    add_key_message_bar(slide, spec.key_message)

    chart_path = (assets.get("charts") or {}).get(spec.data_ref or "")
    if chart_path:
        left   = LAYOUT_RULES["left_margin"]
        top    = LAYOUT_RULES["content_top"]
        width  = LAYOUT_RULES["slide_width"] - LAYOUT_RULES["left_margin"] - LAYOUT_RULES["right_margin"]
        height = Inches(4.8)
        try:
            slide.shapes.add_picture(str(chart_path), left, top, width, height)
        except Exception:
            add_styled_bullets(slide, [f"Chart data: {spec.data_ref}",
                                       "See speaker notes for details."])
    else:
        # Fallback: show bullets
        add_styled_bullets(slide, spec.content_points or
                           ["No chart data available for this section."])

    add_caption(slide, spec.key_message)
    set_notes(slide, spec.speaker_notes)
