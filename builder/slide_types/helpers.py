"""
builder/slide_types/helpers.py — Shared helper functions for all slide builders.
Fonts: Calibri (max 2: Calibri for body, Calibri Light for titles per Guidelines).
Grid: All elements snap to the LAYOUT_RULES grid — no floating/overflow shapes.
"""
from __future__ import annotations

from pptx.slide import Slide
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

from builder.style_constants import (
    TYPOGRAPHY, LAYOUT_RULES, CONTENT_LEFT, CONTENT_WIDTH,
    BRAND_PRIMARY, BRAND_SECONDARY, ACCENT_COLOR, TEXT_DARK, WHITE
)

# Font compliance: max 2 fonts as per Guidelines
FONT_TITLE = "Calibri Light"   # premium feel for headings
FONT_BODY  = "Calibri"         # clean body / labels


def _apply_text_style(run, style_key: str) -> None:
    """Apply TYPOGRAPHY[style_key] to a run — always setting explicit font name."""
    style = TYPOGRAPHY.get(style_key, TYPOGRAPHY["body"])
    run.font.size  = style["size"]
    run.font.bold  = style["bold"]
    run.font.color.rgb = style["color"]
    # Explicit font name prevents cross-machine rendering differences
    run.font.name  = FONT_TITLE if style_key in ("title", "subtitle") else FONT_BODY


def add_title(slide: Slide, title: str, subtitle: str = "") -> None:
    """Add a title (and optional subtitle) text box to the slide."""
    left   = LAYOUT_RULES["left_margin"]
    top    = LAYOUT_RULES["top_margin"]
    width  = CONTENT_WIDTH
    height = LAYOUT_RULES["title_height"]

    # Try to use built-in placeholder[0] (title placeholder)
    try:
        ph = slide.placeholders[0]
        if ph is None:
            raise AttributeError
        ph.text = title
        for para in ph.text_frame.paragraphs:
            for run in para.runs:
                _apply_text_style(run, "title")
    except (KeyError, IndexError, AttributeError, TypeError):
        txb = slide.shapes.add_textbox(left, top, width, height)
        tf  = txb.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        run = p.add_run()
        run.text = title
        _apply_text_style(run, "title")

    if subtitle:
        sub_top = top + height
        try:
            ph = slide.placeholders[1]
            if ph is None:
                raise AttributeError
            ph.text = subtitle
            for para in ph.text_frame.paragraphs:
                for run in para.runs:
                    _apply_text_style(run, "subtitle")
        except (KeyError, IndexError, AttributeError, TypeError):
            txb = slide.shapes.add_textbox(left, sub_top, width, Inches(0.6))
            tf  = txb.text_frame
            p = tf.paragraphs[0]
            run = p.add_run()
            run.text = subtitle
            _apply_text_style(run, "subtitle")


def add_key_message_bar(slide: Slide, message: str) -> None:
    """Thin coloured bar below the title carrying the key message."""
    if not message:
        return
    left   = LAYOUT_RULES["left_margin"]
    top    = LAYOUT_RULES["top_margin"] + LAYOUT_RULES["title_height"]
    width  = CONTENT_WIDTH
    height = LAYOUT_RULES["key_msg_height"]

    txb = slide.shapes.add_textbox(left, top, width, height)
    tf  = txb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    run = p.add_run()
    run.text = f"▌ {message}"
    _apply_text_style(run, "key_msg")


def add_styled_bullets(slide: Slide, points: list,
                        top: Emu | None = None,
                        override_width: Emu | None = None,
                        override_left: Emu | None = None) -> None:
    """Bullet list in the main content area. Supports width/left overrides for split layouts."""
    if not points:
        return
    left   = override_left  if override_left  is not None else CONTENT_LEFT
    _top   = top            if top            is not None else LAYOUT_RULES["content_top"]
    width  = override_width if override_width is not None else CONTENT_WIDTH
    height = LAYOUT_RULES["content_height"]

    # Try placeholder[1] (content area) — only if no override applied
    use_ph = (override_width is None and override_left is None)
    if use_ph:
        try:
            ph = slide.placeholders[1]
            if ph is None:
                raise AttributeError
            tf = ph.text_frame
            tf.clear()
            tf.word_wrap = True
            for i, pt in enumerate(points[:LAYOUT_RULES["max_bullets"]]):
                p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                p.level = 0
                run = p.add_run()
                run.text = pt
                _apply_text_style(run, "body")
            return
        except (KeyError, IndexError, AttributeError, TypeError):
            pass  # fall through to textbox

    txb = slide.shapes.add_textbox(left, _top, width, height)
    tf  = txb.text_frame
    tf.word_wrap = True
    for i, pt in enumerate(points[:LAYOUT_RULES["max_bullets"]]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = f"• {pt}"
        _apply_text_style(run, "body")



def add_two_column_bullets(slide: Slide, points: list[str]) -> None:
    """Split bullets across two columns."""
    mid = (len(points) + 1) // 2
    col_w  = CONTENT_WIDTH / 2 - Inches(0.15)
    col_top = LAYOUT_RULES["content_top"]
    col_h   = LAYOUT_RULES["content_height"]

    for col_idx, col_pts in enumerate([points[:mid], points[mid:]]):
        left = LAYOUT_RULES["left_margin"] + col_idx * (col_w + Inches(0.3))
        txb = slide.shapes.add_textbox(left, col_top, col_w, col_h)
        tf  = txb.text_frame
        tf.word_wrap = True
        for i, pt in enumerate(col_pts):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            run = p.add_run()
            run.text = f"• {pt}"
            _apply_text_style(run, "body")


def add_picture_safe(slide: Slide, img_path: str,
                      left: Emu, top: Emu, width: Emu, height: Emu) -> None:
    """Add picture with boundary check."""
    sw = LAYOUT_RULES["slide_width"]
    sh = LAYOUT_RULES["slide_height"]
    if left + width > sw:
        width = sw - left
    if top + height > sh:
        height = sh - top
    slide.shapes.add_picture(str(img_path), left, top, width, height)


def add_caption(slide: Slide, text: str) -> None:
    """Small caption / source line at bottom of slide."""
    if not text:
        return
    left   = LAYOUT_RULES["left_margin"]
    top    = LAYOUT_RULES["slide_height"] - Inches(0.45)
    width  = CONTENT_WIDTH
    height = Inches(0.4)
    txb = slide.shapes.add_textbox(left, top, width, height)
    tf  = txb.text_frame
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    _apply_text_style(run, "label")


def set_notes(slide: Slide, notes: str) -> None:
    if notes:
        slide.notes_slide.notes_text_frame.text = notes
