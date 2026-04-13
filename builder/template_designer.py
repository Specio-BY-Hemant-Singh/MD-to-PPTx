"""
builder/template_designer.py — 100% Original Programmatic PPTX Template Generator

CRITICAL: No .pptx template files are loaded. Every visual element — backgrounds,
shapes, typography, accents — is pure python-pptx code. No copyright claim possible.

Visual philosophy (premium design):
  - Dark primary panels with bright accent geometry
  - Per-layout distinct background treatments (not generic solid fills)
  - Layered depth: shadows, overlapping shapes, gradient-effect strips
  - Consistent brand geometry: rule lines, corner marks, info bands
  - Content zones clearly delimited for text + image co-placement
"""
from __future__ import annotations

import re as _re
from dataclasses import dataclass
from typing import Optional, Tuple

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

from utils.logger import log_info


# ── Color palettes ────────────────────────────────────────────────────────────

DOMAIN_PALETTES = {
    "finance": {
        "primary":    "#0A2342",   # Deep navy
        "secondary":  "#163A6B",
        "accent":     "#00ACC1",   # Cyan
        "accent2":    "#FFB300",   # Amber
        "background": "#F5F7FA",
        "text":       "#1A1A2E",
        "surface":    "#E3EAF4",
        "dim":        "#8A9BB5",
        "white":      "#FFFFFF",
        "dark_bg":    "#0A2342",
        "chart":      ["#0A2342","#1565C0","#00ACC1","#FFB300","#22C55E","#EF4444"],
    },
    "technology": {
        "primary":    "#0D1117",
        "secondary":  "#6E40C9",
        "accent":     "#3FB950",
        "accent2":    "#58A6FF",
        "background": "#F6F8FA",
        "text":       "#24292F",
        "surface":    "#E8F5E9",
        "dim":        "#8B949E",
        "white":      "#FFFFFF",
        "dark_bg":    "#0D1117",
        "chart":      ["#6E40C9","#3FB950","#58A6FF","#F78166","#E3B341","#39D353"],
    },
    "healthcare": {
        "primary":    "#005F73",
        "secondary":  "#0A9396",
        "accent":     "#94D2BD",
        "accent2":    "#EE9B00",
        "background": "#F0FDFA",
        "text":       "#1A1A1A",
        "surface":    "#CCFBF1",
        "dim":        "#64748B",
        "white":      "#FFFFFF",
        "dark_bg":    "#003D4F",
        "chart":      ["#005F73","#0A9396","#94D2BD","#EE9B00","#BB3E03","#AE2012"],
    },
    "energy": {
        "primary":    "#1B4332",
        "secondary":  "#2D6A4F",
        "accent":     "#52B788",
        "accent2":    "#B7E4C7",
        "background": "#F1F8F4",
        "text":       "#1A1A1A",
        "surface":    "#D8F3DC",
        "dim":        "#74C69D",
        "white":      "#FFFFFF",
        "dark_bg":    "#081C15",
        "chart":      ["#1B4332","#2D6A4F","#52B788","#B7E4C7","#F7C59F","#EF233C"],
    },
    "consulting": {
        "primary":    "#1C1C1E",
        "secondary":  "#3A3A3C",
        "accent":     "#FF9F0A",
        "accent2":    "#30D158",
        "background": "#FFFFFF",
        "text":       "#1C1C1E",
        "surface":    "#F2F2F7",
        "dim":        "#8E8E93",
        "white":      "#FFFFFF",
        "dark_bg":    "#1C1C1E",
        "chart":      ["#1C1C1E","#FF9F0A","#30D158","#0A84FF","#FF375F","#BF5AF2"],
    },
    "default": {
        "primary":    "#1A237E",
        "secondary":  "#283593",
        "accent":     "#5C6BC0",
        "accent2":    "#FFD54F",
        "background": "#FAFAFA",
        "text":       "#212121",
        "surface":    "#E8EAF6",
        "dim":        "#7986CB",
        "white":      "#FFFFFF",
        "dark_bg":    "#0D0D3D",
        "chart":      ["#1A237E","#5C6BC0","#FFD54F","#00ACC1","#FF5722","#4CAF50"],
    },
}

DOMAIN_KEYWORDS = {
    "finance": ["bank", "credit", "financ", "invest", "market", "equity", "debt",
                "revenue", "profit", "insurance", "fund", "capital", "forex",
                "payment", "fintech", "indonesia", "strategy", "portfolio"],
    "technology": ["ai", "tech", "software", "cloud", "api", "data", "cyber",
                   "machine", "learning", "neural", "algorithm", "platform", "saas"],
    "healthcare": ["health", "medical", "clinical", "patient", "drug", "pharma",
                   "hospital", "disease", "treatment", "therapy", "clinical"],
    "energy": ["energy", "solar", "wind", "climate", "emission", "carbon",
               "renewable", "grid", "power", "fossil", "net zero"],
    "consulting": ["consulting", "strategy", "management", "accenture", "mckinsey",
                   "deloitte", "advisory", "transformation", "acquisition", "m&a"],
}


def _hex_to_rgb(h: str) -> RGBColor:
    h = h.lstrip("#")
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def detect_domain(title: str, content_sample: str = "") -> str:
    """Keyword-score document domain from title + first-section content."""
    text = (title + " " + content_sample).lower()
    scores = {d: sum(1 for kw in kws if kw in text)
              for d, kws in DOMAIN_KEYWORDS.items()}
    best = max(scores, key=lambda d: scores[d])
    return best if scores[best] > 0 else "default"


# ── Low-level shape helpers ───────────────────────────────────────────────────

def _rgb(h: str) -> RGBColor:
    return _hex_to_rgb(h)


def _add_rect(slide, left_in, top_in, width_in, height_in,
              fill_hex: str, alpha_pct: int = 100,
              no_line: bool = True) -> object:
    """Add a filled rectangle in inches. Returns the shape."""
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        Inches(left_in), Inches(top_in),
        Inches(width_in), Inches(height_in)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill_hex)
    if no_line:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = _rgb(fill_hex)
    return shape


def _add_tri(slide, left_in, top_in, width_in, height_in,
             fill_hex: str) -> object:
    """Add a right-triangle (MSO shape 5 = Right Triangle)."""
    shape = slide.shapes.add_shape(
        5,  # rt_triangle
        Inches(left_in), Inches(top_in),
        Inches(width_in), Inches(height_in)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill_hex)
    shape.line.fill.background()
    return shape


def _add_oval(slide, left_in, top_in, width_in, height_in,
              fill_hex: str) -> object:
    """Add a circle/oval."""
    shape = slide.shapes.add_shape(
        9,  # ellipse
        Inches(left_in), Inches(top_in),
        Inches(width_in), Inches(height_in)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = _rgb(fill_hex)
    shape.line.fill.background()
    return shape


def _set_bg(slide, fill_hex: str) -> None:
    bg = slide.background
    fill = bg.fill
    fill.solid()
    fill.fore_color.rgb = _rgb(fill_hex)


def _add_label(slide, text, left_in, top_in, width_in, height_in,
               fill_hex, pt, bold=False, align=PP_ALIGN.LEFT,
               wrap=True) -> None:
    txb = slide.shapes.add_textbox(
        Inches(left_in), Inches(top_in),
        Inches(width_in), Inches(height_in)
    )
    tf = txb.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(pt)
    run.font.bold = bold
    run.font.color.rgb = _rgb(fill_hex)


# Slide dimensions (widescreen 13.333 x 7.5 inches)
_W = 13.333
_H = 7.5


# ── Per-slide-type background builders ───────────────────────────────────────

def _title_bg(slide, p: dict) -> None:
    """
    Title slide: full dark primary + right diagonal panel + accent geometry.
    Left third: dark with brand name zone
    Right two-thirds: slightly lighter panel with geometric cuts
    """
    _set_bg(slide, p["primary"])

    # Right panel (lighter)
    _add_rect(slide, _W * 0.38, 0, _W * 0.62, _H, p["secondary"])

    # Diagonal accent block (sharp cut creates diagonal illusion)
    _add_tri(slide, _W * 0.28, 0, _W * 0.14, _H, p["primary"])

    # Bottom accent strip — full width
    _add_rect(slide, 0, _H - 0.12, _W, 0.12, p["accent"])

    # Accent cyan vertical rule (left panel divider)
    _add_rect(slide, _W * 0.38 - 0.04, 0, 0.06, _H, p["accent"])

    # Top-left decorative bar stack
    _add_rect(slide, 0.35, 0.35, 1.6,  0.07, p["accent"])
    _add_rect(slide, 0.35, 0.50, 0.9,  0.07, p["accent2"])
    _add_rect(slide, 0.35, 0.65, 0.55, 0.07, p["dim"])

    # Bottom-right geometric circle (decorative)
    _add_oval(slide, _W - 2.2, _H - 2.2, 3.0, 3.0, p["accent"] + "12")
    _add_oval(slide, _W - 1.6, _H - 1.6, 2.0, 2.0, p["accent"] + "20")

    # Small logo-dot
    _add_oval(slide, 0.38, 0.28, 0.16, 0.16, p["accent"])


def _content_bg(slide, p: dict) -> None:
    """
    Content/standard slide: light background, dark header bar, accent rule.
    """
    _set_bg(slide, p["background"])

    # Dark primary header band
    _add_rect(slide, 0, 0, _W, 1.15, p["primary"])

    # Accent horizontal rule below header
    _add_rect(slide, 0, 1.15, _W, 0.05, p["accent"])

    # Left vertical accent rule (content zone)
    _add_rect(slide, 0.28, 1.28, 0.05, _H - 1.40, p["accent"])

    # Footer strip
    _add_rect(slide, 0, _H - 0.22, _W, 0.22, p["surface"])

    # Footer right badge
    _add_rect(slide, _W - 1.1, _H - 0.22, 1.1, 0.22, p["accent"])

    # Top-right corner decorative mark
    _add_rect(slide, _W - 0.50, 0, 0.50, 0.08, p["accent2"])


def _section_header_bg(slide, p: dict) -> None:
    """
    Section header: dark primary full-bleed + bright accent geometry.
    Bold visual break between sections.
    """
    _set_bg(slide, p["primary"])

    # Large geometric cut — lower-left quadrant
    _add_rect(slide, 0, _H * 0.55, _W * 0.44, _H * 0.45, p["secondary"])

    # Bright accent horizontal band (above the quadrant)
    _add_rect(slide, 0, _H * 0.53, _W, 0.06, p["accent"])

    # Top accent stripe
    _add_rect(slide, 0, 0, _W, 0.08, p["accent"])

    # Right vertical decorative mark
    _add_rect(slide, _W - 0.45, _H * 0.2, 0.05, _H * 0.6, p["accent"])
    _add_rect(slide, _W - 0.35, _H * 0.3, 0.05, _H * 0.4, p["accent2"])

    # Large decorative circle (bottom-right)
    _add_oval(slide, _W - 2.8, _H * 0.4, 3.5, 3.5, p["accent"] + "10")


def _chart_bg(slide, p: dict) -> None:
    """
    Chart slide: clean light bg, thin primary header, chart zone card.
    The chart PNG will be placed inside the card zone.
    """
    _set_bg(slide, p["white"])

    # Thin primary header
    _add_rect(slide, 0, 0, _W, 1.0, p["primary"])
    _add_rect(slide, 0, 1.0, _W, 0.04, p["accent"])

    # Chart zone card (subtle tint background)
    _add_rect(slide, 0.40, 1.12, _W - 0.55, _H - 1.32, p["surface"])

    # Left accent bar on card
    _add_rect(slide, 0.40, 1.12, 0.06, _H - 1.32, p["accent"])

    # Footer
    _add_rect(slide, 0, _H - 0.18, _W, 0.18, p["surface"])
    _add_rect(slide, _W - 0.9, _H - 0.18, 0.9, 0.18, p["accent"])


def _table_bg(slide, p: dict) -> None:
    """
    Table slide: similar to chart but with column header hint geometry.
    """
    _set_bg(slide, p["white"])
    _add_rect(slide, 0, 0, _W, 1.0, p["primary"])
    _add_rect(slide, 0, 1.0, _W, 0.04, p["accent2"])  # amber rule for tables
    _add_rect(slide, 0.40, 1.12, _W - 0.55, _H - 1.32, "#F8F9FA")
    _add_rect(slide, 0.40, 1.12, 0.06, _H - 1.32, p["accent2"])
    _add_rect(slide, 0, _H - 0.18, _W, 0.18, p["surface"])
    _add_rect(slide, _W - 0.9, _H - 0.18, 0.9, 0.18, p["accent2"])


def _exec_summary_bg(slide, p: dict) -> None:
    """
    Exec summary: two-zone split — left bullets, right KPI card panel.
    """
    _set_bg(slide, p["background"])
    # Header
    _add_rect(slide, 0, 0, _W, 1.10, p["primary"])
    _add_rect(slide, 0, 1.10, _W, 0.05, p["accent"])

    # Right panel (visual zone for stats/image)
    _add_rect(slide, _W * 0.55, 1.18, _W * 0.44, _H - 1.35, p["surface"])
    _add_rect(slide, _W * 0.55, 1.18, 0.05, _H - 1.35, p["accent"])

    # Footer
    _add_rect(slide, 0, _H - 0.18, _W, 0.18, p["surface"])
    _add_rect(slide, _W - 0.9, _H - 0.18, 0.9, 0.18, p["accent"])


def _infographic_bg(slide, p: dict) -> None:
    """Infographic: open canvas with accent framing."""
    _set_bg(slide, p["background"])
    _add_rect(slide, 0, 0, _W, 1.05, p["primary"])
    _add_rect(slide, 0, 1.05, _W, 0.05, p["accent2"])
    # Subtle corner geometry
    _add_rect(slide, 0, _H - 0.5, 2.5, 0.5, p["surface"])
    _add_rect(slide, _W - 2.5, _H - 0.5, 2.5, 0.5, p["surface"])
    # Thin left/right rails
    _add_rect(slide, 0.22, 1.18, 0.04, _H - 1.35, p["dim"] + "88")
    _add_rect(slide, _W - 0.26, 1.18, 0.04, _H - 1.35, p["dim"] + "88")


def _agenda_bg(slide, p: dict) -> None:
    """Agenda: numbered icon grid layout with accent column."""
    _set_bg(slide, p["background"])
    _add_rect(slide, 0, 0, _W, 1.10, p["primary"])
    _add_rect(slide, 0, 1.10, _W, 0.05, p["accent"])
    # Left numbering column
    _add_rect(slide, 0, 1.15, 0.80, _H - 1.32, p["secondary"])
    _add_rect(slide, 0.80, 1.15, 0.04, _H - 1.32, p["accent"])
    # Footer
    _add_rect(slide, 0, _H - 0.18, _W, 0.18, p["surface"])


def _conclusion_bg(slide, p: dict) -> None:
    """
    Conclusion: dark full-bleed + bright bottom takeaway strip.
    Creates strong visual closure.
    """
    _set_bg(slide, p["primary"])

    # Bright bottom action panel
    panel_h = _H * 0.28
    _add_rect(slide, 0, _H - panel_h, _W, panel_h, p["accent"])

    # Divider above panel
    _add_rect(slide, 0, _H - panel_h - 0.06, _W, 0.06, p["accent2"])

    # Large decorative background circle
    _add_oval(slide, -1.5, -1.5, 5.5, 5.5, p["secondary"] + "55")

    # Top bar
    _add_rect(slide, 0, 0, _W, 0.08, p["accent2"])

    # Right panel diagonal implication
    _add_rect(slide, _W * 0.62, 0, _W * 0.38, _H - panel_h, p["secondary"])
    _add_tri(slide, _W * 0.52, 0, _W * 0.14, _H - panel_h, p["primary"])

    # Vertical accent marks
    _add_rect(slide, 0.30, _H * 0.15, 0.05, _H * 0.55, p["accent"])


# ── Dispatcher ────────────────────────────────────────────────────────────────

_BUILDERS = {
    "title":          _title_bg,
    "agenda":         _agenda_bg,
    "exec_summary":   _exec_summary_bg,
    "section_header": _section_header_bg,
    "content":        _content_bg,
    "chart":          _chart_bg,
    "table":          _table_bg,
    "infographic":    _infographic_bg,
    "conclusion":     _conclusion_bg,
}


# ── Text color lookup ─────────────────────────────────────────────────────────

def get_text_colors_for_slide(slide_type: str, theme: "TemplateTheme") -> dict:
    """Returns color hints for text placed on this slide type."""
    dark_types = {"title", "section_header", "conclusion"}
    p = theme.palette
    if slide_type in dark_types:
        return {"title": p["white"], "body": p["background"],
                "accent": p["accent"], "dim": p["dim"]}
    else:
        return {"title": p["white"],   # placed on dark header band
                "body": p["text"], "accent": p["accent"], "dim": p["dim"]}


# ── Public API ────────────────────────────────────────────────────────────────

@dataclass
class TemplateTheme:
    """Carries the palette, Presentation object, and chart palette for all assets."""
    domain: str
    palette: dict
    prs: "Presentation"

    def primary(self) -> RGBColor:
        return _rgb(self.palette["primary"])
    def accent(self) -> RGBColor:
        return _rgb(self.palette["accent"])
    def text_color(self) -> RGBColor:
        return _rgb(self.palette["text"])
    def bg_color(self) -> RGBColor:
        return _rgb(self.palette["background"])
    def white(self) -> RGBColor:
        return _rgb(self.palette["white"])
    def chart_palette(self) -> list:
        return self.palette.get("chart", [self.palette["primary"],
                                           self.palette["accent"]])
    def bg_hex(self) -> str:
        return self.palette["background"]


def design_template(domain: str = "default",
                    tone: str = "professional",
                    palette_hint: Optional[str] = None) -> TemplateTheme:
    """
    Build a 100% programmatic PPTX template from scratch.
    No .pptx files are referenced. Returns a TemplateTheme.
    """
    key = domain.lower().strip()
    if key not in DOMAIN_PALETTES:
        key = "default"
    palette = dict(DOMAIN_PALETTES[key])

    if tone == "dark" and key not in ("technology",):
        palette["background"] = palette["dark_bg"]
        palette["text"] = palette["white"]
        palette["surface"] = palette["secondary"]
    elif tone == "minimal":
        palette["primary"] = "#1C1C1E"
        palette["secondary"] = "#3A3A3C"
        palette["surface"] = "#F2F2F7"

    if palette_hint:
        palette["primary"] = palette_hint

    log_info(f"  [TemplateDesigner] Domain={key!r} Tone={tone!r} "
             f"Primary={palette['primary']} Accent={palette['accent']}")

    prs = Presentation()
    prs.slide_width  = Inches(13.333)
    prs.slide_height = Inches(7.5)

    return TemplateTheme(domain=key, palette=palette, prs=prs)


def apply_slide_background(slide, slide_type: str, theme: TemplateTheme) -> None:
    """Apply the themed, layered background to a slide based on its type."""
    builder = _BUILDERS.get(slide_type, _content_bg)
    builder(slide, theme.palette)
