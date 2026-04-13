"""
builder/master_loader.py — Loads the Slide Master PPTX and extracts brand styles.
"""
from __future__ import annotations

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Pt

from utils.logger import log_info, log_warning


def load_master(master_path: str) -> Presentation:
    """
    Load *master_path* as a template — inherits all master styling.
    Clears every existing slide so only the master/layouts remain.

    Uses a double-clean strategy:
    1. Remove all entries from _sldIdLst (the slide index)
    2. Purge the slide parts from the package, preventing duplicate XML names
       when python-pptx later writes new slides (slide1.xml etc.)
    """
    prs = Presentation(str(master_path))

    # Step 1: collect all existing slide parts (before clearing)
    existing_parts = [prs.slides._sldIdLst[i] for i in range(len(prs.slides._sldIdLst))]

    # Step 2: clear the presentation's slide ID list
    xml_slides = prs.slides._sldIdLst
    for slide_id in list(xml_slides):
        xml_slides.remove(slide_id)

    # Step 3: drop slide parts from the package part-name registry so
    # python-pptx doesn't re-use existing filenames (avoids duplicate XML names)
    try:
        slides_part = prs.slides._pPr if hasattr(prs.slides, '_pPr') else None
        pkg = prs.part.package
        # Walk all loaded parts and drop slide-type parts
        for uri, part in list(pkg._parts.items()):
            if "/slides/slide" in str(uri) and "_rels" not in str(uri):
                del pkg._parts[uri]
    except Exception:
        pass  # Non-fatal: worst case we get UserWarning from zipfile, not corruption

    log_info(f"Loaded master: {master_path}  "
             f"({len(prs.slide_layouts)} layouts available)")
    return prs


def extract_master_styles(prs: Presentation) -> dict:
    """
    Extract font names and theme colours from the master for use in
    matplotlib chart/infographic generation.
    Returns a dict with keys: body_font, title_font, brand_colors (list of hex).
    """
    styles: dict = {
        "body_font":   "Calibri",
        "title_font":  "Calibri",
        "brand_colors": [],
    }

    master = prs.slide_masters[0]

    # Font extraction from master shapes
    for shape in master.shapes:
        if shape.has_text_frame:
            for para in shape.text_frame.paragraphs:
                if para.runs:
                    fn = para.runs[0].font.name
                    if fn:
                        styles["body_font"] = fn
                        break

    # Theme colour extraction via lxml
    try:
        from lxml import etree
        nsmap = {
            "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
            "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
        }
        theme_el = master._element.find(
            ".//{http://schemas.openxmlformats.org/drawingml/2006/main}theme"
        )
        if theme_el is None:
            # Try via theme part reference
            from pptx.opc.constants import RELATIONSHIP_TYPE as RT
            theme_part = None
            for rel in master.part.rels.values():
                if "theme" in rel.reltype.lower():
                    theme_part = rel.target_part
                    break
            if theme_part is not None:
                theme_el = theme_part._element

        if theme_el is not None:
            clr_els = theme_el.findall(
                ".//{http://schemas.openxmlformats.org/drawingml/2006/main}srgbClr"
            )
            seen = []
            for el in clr_els:
                val = el.get("val", "")
                if val and val not in seen:
                    seen.append(val)
                    styles["brand_colors"].append(f"#{val.upper()}")
                if len(seen) >= 6:
                    break
    except Exception as exc:
        log_warning(f"Could not extract theme colours: {exc}")

    if not styles["brand_colors"]:
        # Fallback to hardcoded brand palette
        styles["brand_colors"] = [
            "#004C97", "#00A0E3", "#7DC242", "#F7941D", "#ED1C24", "#8B5CF6"
        ]

    log_info(f"Master styles: font={styles['body_font']}, "
             f"colours={styles['brand_colors'][:3]}")
    return styles
