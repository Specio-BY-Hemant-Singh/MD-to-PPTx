"""builder/slide_types/conclusion_slide.py"""
from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import (
    add_title, add_key_message_bar, add_styled_bullets, set_notes
)


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title, spec.subtitle)
    add_key_message_bar(slide, spec.key_message)
    add_styled_bullets(slide, spec.content_points or [])
    set_notes(slide, spec.speaker_notes)
