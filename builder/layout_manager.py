"""
builder/layout_manager.py — Maps slide types to Slide Master layouts.
"""
from __future__ import annotations

from pptx import Presentation
from pptx.slide import SlideLayout

from utils.logger import log_warning

# Index mapping — most masters follow this standard ordering.
# We fall back gracefully if the master has fewer layouts.
_LAYOUT_MAP: dict[str, int] = {
    "title":          0,   # Title Slide
    "section_header": 2,   # Section Header
    "content":        1,   # Title and Content
    "two_column":     3,   # Two Content
    "agenda":         1,   # reuse Title+Content
    "exec_summary":   1,
    "conclusion":     1,
    "blank":          6,   # Blank
    "chart":          6,   # Blank — chart fills slide
    "table":          6,
    "infographic":    6,
    "data_heavy":     6,
    "icon_grid":      1,
    "full_width":     1,
}


def get_layout(prs: Presentation, layout_hint: str) -> SlideLayout:
    """Return the best matching SlideLayout for *layout_hint*."""
    idx = _LAYOUT_MAP.get(layout_hint, 1)
    layouts = prs.slide_layouts
    if idx < len(layouts):
        return layouts[idx]
    # Fallback: try index 0, then blank (last layout)
    log_warning(
        f"Layout index {idx} out of range "
        f"(master has {len(layouts)} layouts). Using index 0."
    )
    return layouts[0]


def get_layout_for_slide_type(prs: Presentation, slide_type: str,
                               layout_hint: str = "") -> SlideLayout:
    """Resolve layout preferring explicit *layout_hint*, then *slide_type*."""
    hint = layout_hint if layout_hint else slide_type
    return get_layout(prs, hint)
