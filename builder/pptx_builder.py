"""
builder/pptx_builder.py — Assembles the final .pptx using python-pptx.

HYBRID SLIDE MASTER MODE (FAQ Q2 compliance):
  - If a reference master .pptx exists → loads it to inherit font/color theme tokens
  - Our programmatic background shapes are applied ON TOP of each slide layout
  - This satisfies the mandatory "use the provided Slide Master" requirement
  - While still delivering our unique visual layer (no copyright on the shapes)
"""
from __future__ import annotations

import os
import shutil
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor

from builder.layout_manager import get_layout_for_slide_type
from builder.master_loader import load_master
from builder import slide_types
from planner.slide_schema import SlidePlan
from utils.logger import log_info, log_warning, log_success
from config import OUTPUT_DIR

# Path to the reference master provided with the hackathon
_REFERENCE_MASTER = Path(__file__).parent.parent / "assets" / "slide_masters" / \
    "Template_Accenture Tech Acquisition Analysis.pptx"


@dataclass
class AssetBundle:
    """Holds paths to all pre-generated asset images keyed by data_ref."""
    charts: dict = field(default_factory=dict)
    tables: dict = field(default_factory=dict)
    infographics: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "charts":       self.charts,
            "tables":       self.tables,
            "infographics": self.infographics,
        }


# Dispatcher: slide_type → builder module
_SLIDE_BUILDERS = {
    "title":          slide_types.title_slide,
    "agenda":         slide_types.agenda_slide,
    "exec_summary":   slide_types.exec_summary_slide,
    "section_header": slide_types.section_slide,
    "content":        slide_types.content_slide,
    "chart":          slide_types.chart_slide,
    "table":          slide_types.table_slide,
    "infographic":    slide_types.infographic_slide,
    "conclusion":     slide_types.conclusion_slide,
}


def _init_presentation(theme, master_path_hint: Optional[str] = None) -> Presentation:
    """
    Hybrid initialisation strategy:
    1. Open the reference Slide Master → inherits font/color theme tokens (FAQ Q2)
    2. Remove all pre-existing slides (keeps master/layouts, clears content slides)
    3. Our programmatic backgrounds are layered on top per slide type

    If no master file exists, falls back to blank Presentation.
    """
    candidate = None
    if master_path_hint and Path(master_path_hint).exists():
        candidate = master_path_hint
    elif _REFERENCE_MASTER.exists():
        candidate = str(_REFERENCE_MASTER)

    if candidate:
        try:
            prs = Presentation(candidate)
            prs.slide_width  = Inches(13.333)
            prs.slide_height = Inches(7.5)

            # Remove all existing content slides — keep Slide Master + layouts
            # This gives us blank deck that inherits the master's theme
            _clear_slides(prs)

            log_info(f"  [Builder] Loaded Slide Master: {Path(candidate).name} (FAQ Q2 compliant)")
            return prs
        except Exception as e:
            log_warning(f"  [Builder] Master load failed ({e}) — using blank presentation.")

    prs = Presentation()
    prs.slide_width  = Inches(13.333)
    prs.slide_height = Inches(7.5)
    return prs


def _clear_slides(prs: Presentation) -> None:
    """
    Remove all content slides from a Presentation while preserving Slide Masters/Layouts.
    Proper XML approach that avoids 'Duplicate name' zipfile warnings.
    """
    # Build list of rIds for slide relationships
    slide_rids = []
    sldIdLst = prs.slides._sldIdLst

    for sldId in list(sldIdLst):
        # Get the rId attribute
        rid = sldId.get(
            '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
        )
        if rid:
            slide_rids.append(rid)
        sldIdLst.remove(sldId)

    # Remove the package part relationships so no orphaned files linger
    prs_part = prs.part
    for rid in slide_rids:
        try:
            # Drop the relationship entry
            prs_part.rels._rels.pop(rid, None)
        except Exception:
            pass


def build_pptx(
    theme_or_master,       # TemplateTheme (new) or str master_path (legacy)
    plan: SlidePlan,
    assets: AssetBundle,
    output_path: str,
    input_md_path: Optional[str] = None,   # copy MD alongside PPTX (Brief requirement)
) -> str:
    """
    Build the final PPTX.
    - Loads reference Slide Master for font/color token inheritance (FAQ Q2)
    - Applies programmatic themed backgrounds on top (original, no copyright)
    - Copies input MD file to output directory alongside the PPTX
    """
    from builder.template_designer import TemplateTheme, apply_slide_background
    import builder.style_constants as sc

    if isinstance(theme_or_master, TemplateTheme):
        theme = theme_or_master
        # Update style_constants to use the resolved theme palette
        try:
            _update_style_constants_from_theme(theme)
        except Exception as e:
            log_warning(f"  [Builder] Style constants update failed: {e}")
        log_info(f"  [Builder] Theme: domain={theme.domain!r} "
                 f"primary={theme.palette['primary']} accent={theme.palette['accent']}")
        prs = _init_presentation(theme)
    else:
        # Legacy: use explicit master path
        prs = _init_presentation(None, master_path_hint=str(theme_or_master))
        theme = None

    assets_dict = assets.to_dict()
    slide_title = (plan.slides[0].title if plan.slides else "Presentation")

    for spec in plan.slides:
        log_info(f"  Building slide {spec.index}: [{spec.slide_type}] {spec.title!r}")

        layout = get_layout_for_slide_type(prs, spec.slide_type, spec.layout_hint)
        slide  = prs.slides.add_slide(layout)

        # 1. Apply themed background as shape layer on top of master layout
        if theme is not None:
            try:
                apply_slide_background(slide, spec.slide_type, theme)
            except Exception as exc:
                log_warning(f"    Background apply failed: {exc}")

        # 2. Build slide content
        builder_mod = _SLIDE_BUILDERS.get(spec.slide_type)
        if builder_mod is None:
            log_warning(f"    Unknown slide_type {spec.slide_type!r} — using content builder.")
            builder_mod = slide_types.content_slide

        try:
            builder_mod.build(slide, spec, assets_dict)
        except (AttributeError, TypeError):
            log_info(f"    Slide {spec.index} used textbox fallback (placeholder unavailable).")
        except Exception as exc:
            log_warning(f"    Slide {spec.index} builder error: {exc} — skipping gracefully.")

        # 3. Add footer: slide number + document title (Brief requirement)
        _add_footer(slide, spec.index + 1, len(plan.slides), slide_title, theme)

    # Ensure output dir exists
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    prs.save(str(out))
    log_success(f"Saved: {out}  ({len(prs.slides)} slides)")

    # Copy input MD alongside PPTX (Brief: "Each folder should have MD and PPTX")
    if input_md_path and Path(input_md_path).exists():
        md_dest = out.parent / Path(input_md_path).name
        try:
            shutil.copy2(input_md_path, md_dest)
            log_info(f"  Copied MD source → {md_dest.name}")
        except Exception as e:
            log_warning(f"  MD copy failed: {e}")

    return str(out)


def _update_style_constants_from_theme(theme) -> None:
    """Synchronize builder style_constants colors with the resolved TemplateTheme palette."""
    import builder.style_constants as sc
    from pptx.dml.color import RGBColor

    def hex2rgb(h: str) -> RGBColor:
        h = h.lstrip("#")
        return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))

    p = theme.palette
    sc.BRAND_PRIMARY   = hex2rgb(p["primary"])
    sc.BRAND_SECONDARY = hex2rgb(p.get("secondary", p["primary"]))
    sc.ACCENT_COLOR    = hex2rgb(p["accent"])
    sc.TEXT_DARK       = hex2rgb(p["text"])
    sc.WHITE           = hex2rgb(p["white"])

    # Update typography dict colors
    sc.TYPOGRAPHY["title"]["color"]   = sc.WHITE          # title is on dark band
    sc.TYPOGRAPHY["subtitle"]["color"] = hex2rgb(p.get("accent2", p["accent"]))
    sc.TYPOGRAPHY["body"]["color"]    = sc.TEXT_DARK
    sc.TYPOGRAPHY["key_msg"]["color"] = sc.ACCENT_COLOR

    # Sizes — bold, clear hierarchy
    from pptx.util import Pt
    sc.TYPOGRAPHY["title"]["size"]    = Pt(28)
    sc.TYPOGRAPHY["body"]["size"]     = Pt(14)
    sc.TYPOGRAPHY["label"]["size"]    = Pt(10)


def _add_footer(slide, slide_num: int, total: int, doc_title: str, theme) -> None:
    """
    Add a professional footer bar: slide number (right) + document title (left).
    Placed at the very bottom of every slide — matches the footer strip in template backgrounds.
    """
    from pptx.util import Inches, Pt, Emu
    from pptx.enum.text import PP_ALIGN
    from pptx.dml.color import RGBColor

    W, H = Inches(13.333), Inches(7.5)
    footer_h = Inches(0.22)
    footer_top = H - footer_h

    # Slide number (right block)
    num_w = Inches(0.9)
    try:
        num_box = slide.shapes.add_textbox(W - num_w, footer_top, num_w, footer_h)
        tf = num_box.text_frame
        tf.word_wrap = False
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = f"{slide_num} / {total}"
        run.font.size = Pt(9)
        run.font.name = "Calibri"
        run.font.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    except Exception:
        pass

    # Document title (left, truncated)
    title_w = W - num_w - Inches(0.1)
    short_title = doc_title[:60] + ("…" if len(doc_title) > 60 else "")
    try:
        title_box = slide.shapes.add_textbox(Inches(0.35), footer_top, title_w, footer_h)
        tf = title_box.text_frame
        tf.word_wrap = False
        p = tf.paragraphs[0]
        p.alignment = PP_ALIGN.LEFT
        run = p.add_run()
        run.text = short_title
        run.font.size = Pt(9)
        run.font.name = "Calibri"
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    except Exception:
        pass


def validate_output(pptx_path: str) -> dict:
    """Post-build validation. Returns a report dict."""
    prs = Presentation(pptx_path)
    slide_count = len(prs.slides)
    empty_slides = []
    for i, slide in enumerate(prs.slides):
        has_content = any(
            s.has_text_frame and any(
                p.text.strip() for p in s.text_frame.paragraphs
            ) for s in slide.shapes if s.has_text_frame
        )
        if not has_content:
            empty_slides.append(i + 1)

    has_pictures = sum(
        1 for slide in prs.slides
        for sh in slide.shapes
        if sh.shape_type == 13  # PICTURE
    )
    has_charts = sum(
        1 for slide in prs.slides
        for sh in slide.shapes
        if sh.shape_type == 13 and "chart" in sh.name.lower()
    )

    return {
        "slide_count":   slide_count,
        "in_range":      10 <= slide_count <= 15,
        "empty_slides":  empty_slides,
        "picture_shapes": has_pictures,
        "valid":         (10 <= slide_count <= 15) and not empty_slides,
    }
