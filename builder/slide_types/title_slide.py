"""builder/slide_types/title_slide.py"""
from planner.slide_schema import SlideSpec
from builder.slide_types.helpers import add_title, set_notes


def build(slide, spec: SlideSpec, assets: dict) -> None:
    add_title(slide, spec.title, spec.subtitle)
    set_notes(slide, spec.speaker_notes)
