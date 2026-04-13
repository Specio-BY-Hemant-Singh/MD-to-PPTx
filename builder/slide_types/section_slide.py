"""builder/slide_types/section_slide.py"""
from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import add_title, set_notes


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title, spec.subtitle or spec.key_message)
    set_notes(slide, spec.speaker_notes)
