"""builder/slide_types/table_slide.py"""
from pptx.util import Inches

from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import (
    add_title, add_key_message_bar, add_styled_bullets,
    add_caption, set_notes, LAYOUT_RULES
)


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title)
    add_key_message_bar(slide, spec.key_message)

    table_path = (assets.get("tables") or {}).get(spec.data_ref or "")
    if table_path:
        left   = LAYOUT_RULES["left_margin"]
        top    = LAYOUT_RULES["content_top"]
        width  = LAYOUT_RULES["slide_width"] - 2 * LAYOUT_RULES["left_margin"]
        height = Inches(4.5)
        try:
            slide.shapes.add_picture(str(table_path), left, top, width, height)
        except Exception:
            add_styled_bullets(slide, spec.content_points or
                               ["Table data see speaker notes."])
    else:
        add_styled_bullets(slide, spec.content_points or
                           ["No table data available for this section."])

    add_caption(slide, spec.key_message)
    set_notes(slide, spec.speaker_notes)
