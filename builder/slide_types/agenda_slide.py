"""builder/slide_types/agenda_slide.py"""
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import (
    add_title, add_key_message_bar, set_notes,
    LAYOUT_RULES, CONTENT_LEFT, CONTENT_WIDTH, BRAND_PRIMARY
)
from config import BRAND_COLORS


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title)
    add_key_message_bar(slide, spec.key_message)

    points = spec.content_points or []
    if not points:
        set_notes(slide, spec.speaker_notes)
        return

    # Render as icon-style numbered grid (up to 6 items)
    n = min(len(points), 6)
    cols = min(n, 3)
    rows = (n + cols - 1) // cols

    item_w = CONTENT_WIDTH / cols
    item_h = Inches(1.4)
    start_top = LAYOUT_RULES["content_top"] + Inches(0.1)

    for idx, pt in enumerate(points[:n]):
        r, c = divmod(idx, cols)
        left = CONTENT_LEFT + c * item_w
        top  = start_top + r * item_h

        # Number badge
        badge = slide.shapes.add_textbox(
            left, top, Inches(0.5), Inches(0.5)
        )
        tf = badge.text_frame
        p  = tf.paragraphs[0]
        run = p.add_run()
        run.text = str(idx + 1)
        run.font.bold  = True
        run.font.size  = Pt(16)
        run.font.color.rgb = RGBColor(*bytes.fromhex(
            BRAND_COLORS[idx % len(BRAND_COLORS)].lstrip("#")
        ))

        # Label
        lbl = slide.shapes.add_textbox(
            left + Inches(0.55), top, item_w - Inches(0.6), Inches(0.9)
        )
        tf = lbl.text_frame
        tf.word_wrap = True
        p  = tf.paragraphs[0]
        run = p.add_run()
        run.text = pt
        run.font.size  = Pt(13)
        run.font.bold  = False
        run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x2E)

    set_notes(slide, spec.speaker_notes)
