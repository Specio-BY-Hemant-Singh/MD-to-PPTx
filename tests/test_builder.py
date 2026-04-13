"""
tests/test_builder.py — Integration test: build a PPTX from a fake plan
without the Claude API and without a real slide master.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from pathlib import Path
from pptx import Presentation

from planner.slide_schema import SlidePlan, SlideSpec
from builder.pptx_builder import validate_output


def _minimal_master(tmp_path) -> str:
    """Create a blank PPTX to act as a slide master template."""
    p = Presentation()
    path = str(tmp_path / "master.pptx")
    p.save(path)
    return path


def _minimal_plan(n: int = 10) -> SlidePlan:
    types = ["title", "agenda", "exec_summary"] + \
            ["content"] * (n - 4) + ["conclusion"]
    slides = [
        SlideSpec(index=i+1, slide_type=t, title=f"Slide {i+1}",
                  key_message="Key message here",
                  content_points=["Point one", "Point two"])
        for i, t in enumerate(types[:n])
    ]
    return SlidePlan(slide_count=n, slides=slides)


def test_build_basic(tmp_path):
    from builder.pptx_builder import build_pptx, AssetBundle
    master = _minimal_master(tmp_path)
    plan   = _minimal_plan(10)
    out    = str(tmp_path / "out.pptx")
    build_pptx(master, plan, AssetBundle(), out)
    assert Path(out).exists()
    prs = Presentation(out)
    assert len(prs.slides) == 10


def test_validate_output(tmp_path):
    from builder.pptx_builder import build_pptx, AssetBundle
    master = _minimal_master(tmp_path)
    plan   = _minimal_plan(10)
    out    = str(tmp_path / "out.pptx")
    build_pptx(master, plan, AssetBundle(), out)
    report = validate_output(out)
    assert report["slide_count"] == 10
    assert report["in_range"] is True
