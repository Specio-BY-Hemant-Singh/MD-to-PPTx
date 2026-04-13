"""
builder/style_constants.py — Typography and layout rules for PPTX slide builders.
Values are overridden at runtime by master_loader.extract_master_styles().
"""
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

# ── Brand colours (defaults — overridden from master) ─────────────────────────
BRAND_PRIMARY   = RGBColor(0x00, 0x4C, 0x97)
BRAND_SECONDARY = RGBColor(0x00, 0xA0, 0xE3)
ACCENT_COLOR    = RGBColor(0x7D, 0xC2, 0x42)
TEXT_DARK       = RGBColor(0x1A, 0x1A, 0x2E)
TEXT_MUTED      = RGBColor(0x6B, 0x72, 0x80)
WHITE           = RGBColor(0xFF, 0xFF, 0xFF)

# ── Typography ─────────────────────────────────────────────────────────────────
TYPOGRAPHY = {
    "title":    {"size": Pt(32), "bold": True,  "color": BRAND_PRIMARY},
    "subtitle": {"size": Pt(18), "bold": False, "color": BRAND_SECONDARY},
    "body":     {"size": Pt(14), "bold": False, "color": TEXT_DARK},
    "label":    {"size": Pt(11), "bold": False, "color": TEXT_MUTED},
    "key_msg":  {"size": Pt(13), "bold": True,  "color": ACCENT_COLOR},
}

# ── Layout grid ────────────────────────────────────────────────────────────────
LAYOUT_RULES = {
    "left_margin":          Inches(0.5),
    "right_margin":         Inches(0.5),
    "top_margin":           Inches(0.5),
    "title_height":         Inches(1.2),
    "key_msg_height":       Inches(0.4),
    "content_top":          Inches(2.0),     # below title + key_msg bar
    "content_height":       Inches(4.5),
    "slide_width":          Inches(13.33),   # 16:9 widescreen
    "slide_height":         Inches(7.5),
    "max_bullets":          5,
    "max_words_per_bullet": 12,
}

# Derived convenience values
CONTENT_LEFT   = LAYOUT_RULES["left_margin"]
CONTENT_TOP    = LAYOUT_RULES["content_top"]
CONTENT_WIDTH  = LAYOUT_RULES["slide_width"] - LAYOUT_RULES["left_margin"] - LAYOUT_RULES["right_margin"]
CONTENT_HEIGHT = LAYOUT_RULES["content_height"]
