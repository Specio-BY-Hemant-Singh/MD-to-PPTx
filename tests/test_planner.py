"""
tests/test_planner.py — Unit tests for the slide planner and schema.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from planner.slide_schema import SlidePlan, SlideSpec
from planner.content_planner import compute_target_slide_count, plan_slides_fallback
from parser.md_parser import ParsedDocument, Section, TableData, NumericFact


def _make_doc(**kwargs) -> ParsedDocument:
    defaults = dict(
        title="Test",
        subtitle="",
        toc=[],
        executive_summary="Summary text.",
        sections=[Section(level=1, title=f"Sec {i}", content="content") for i in range(5)],
        all_tables=[TableData("T1", ["A", "B"], [["a", "1"]])],
        all_numeric_data=[NumericFact("$1M", "context")],
        word_count=500,
        estimated_complexity="medium",
    )
    defaults.update(kwargs)
    return ParsedDocument(**defaults)


def test_compute_slide_count():
    doc = _make_doc(sections=[Section(1, f"S{i}", "") for i in range(10)])
    count = compute_target_slide_count(doc)
    assert 10 <= count <= 15


def test_fallback_plan():
    doc  = _make_doc()
    plan = plan_slides_fallback(doc, 10)
    assert isinstance(plan, SlidePlan)
    assert 10 <= plan.slide_count <= 15
    types = [s.slide_type for s in plan.slides]
    assert "title" in types
    assert "conclusion" in types


def test_slide_spec_bullet_trim():
    spec = SlideSpec(
        index=1, slide_type="content", title="T", key_message="KM",
        content_points=["word " * 15, "short"] * 4,   # 8 points, long
    )
    assert len(spec.content_points) <= 5
    for bp in spec.content_points:
        assert len(bp.split()) <= 13   # 12 words + ellipsis word


def test_slide_plan_validation():
    slides = [
        SlideSpec(index=i+1, slide_type="content", title=f"Slide {i+1}", key_message="KM")
        for i in range(10)
    ]
    plan = SlidePlan(slide_count=10, slides=slides)
    assert plan.slide_count == 10
