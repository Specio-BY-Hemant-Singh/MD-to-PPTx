"""
planner/slide_schema.py — Pydantic models for the slide blueprint.
"""
from __future__ import annotations

from typing import List, Optional
from pydantic import BaseModel, Field, model_validator


class SlideSpec(BaseModel):
    index: int
    slide_type: str = Field(
        ...,
        pattern=r'^(title|agenda|exec_summary|section_header|content|chart|table|infographic|conclusion)$'
    )
    title: str
    subtitle: str = ""
    key_message: str
    content_points: List[str] = Field(default_factory=list)
    data_ref: Optional[str] = None
    chart_type: Optional[str] = None   # bar|pie|line|area
    infographic_type: Optional[str] = None  # process_flow|timeline|comparison|stats_block
    layout_hint: str = "full_width"    # two_column|full_width|icon_grid|data_heavy|blank
    speaker_notes: str = ""

    @model_validator(mode="after")
    def trim_bullets(self) -> "SlideSpec":
        # Enforce max 5 bullets of max 12 words each
        trimmed = []
        for point in self.content_points[:5]:
            words = point.split()
            if len(words) > 12:
                point = " ".join(words[:12]) + "…"
            trimmed.append(point)
        self.content_points = trimmed
        return self


class SlidePlan(BaseModel):
    slide_count: int = Field(..., ge=10, le=15)
    slides: List[SlideSpec]

    @model_validator(mode="after")
    def count_matches_slides(self) -> "SlidePlan":
        self.slide_count = len(self.slides)
        return self
