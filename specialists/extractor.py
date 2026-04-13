"""
specialists/extractor.py — Structured data extraction with nvidia/nemotron-3-super-120b-a12b.

Benchmark:  120B MoE | 1M context | best open reasoning model on NVIDIA NIM.
Why chosen: Implicit numeric data requires reasoning ("grew from $4.2B to $6.6B" → series).
            Messy markdown tables with merged cells / mixed units need repair.
            1M context handles entire data-heavy sections without truncation.
            Gemma 4 passes an extraction_hint describing the expected data shape — this
            dramatically improves accuracy vs. a generic prompt.
"""
from __future__ import annotations

import json
from typing import List, Optional
from pydantic import BaseModel, ValidationError

from parser.md_parser import Section
from utils.nvidia_client import get_nvidia_client
from utils.rate_limiter import throttle
from utils.logger import log_info, log_warning
from config import MODEL_EXTRACTOR, EXTRACTOR_TEMPERATURE


# ── Output schema ──────────────────────────────────────────────────────────────

class SeriesData(BaseModel):
    name: str
    values: List[float]


class ExtractedData(BaseModel):
    chart_title: str
    chart_type: str          # bar | pie | line | area | table
    x_label: str = ""
    y_label: str = ""
    series: List[SeriesData]
    categories: List[str]
    unit: str = ""           # % | $ | B | M | K | count


# ── Prompt ─────────────────────────────────────────────────────────────────────

_EXTRACT_PROMPT = """\
You are a structured data extractor. Extract all numerical data from the section below.
Expected data shape: {hint}

Return ONLY valid JSON matching this schema exactly. No preamble, no markdown fences:
{{
  "chart_title": "string",
  "chart_type": "bar|pie|line|area|table",
  "x_label": "string",
  "y_label": "string",
  "series": [{{"name": "string", "values": [number, ...]}}],
  "categories": ["string", ...],
  "unit": "string (%|$|B|M|K|count)"
}}

If no structured numeric data can be extracted, return exactly: {{"error": "no_structured_data"}}

Section: {title}
{content}"""


# ── Public API ─────────────────────────────────────────────────────────────────

def extract_with_nemotron_super(section: Section,
                                 hint: str) -> Optional[ExtractedData]:
    """
    Call nemotron-3-super-120b-a12b to extract chart-ready JSON from *section*.
    *hint* is a Gemma 4-generated description of the expected data shape.
    Returns None if no structured data is found or extraction fails.
    """
    client = get_nvidia_client()
    prompt = _EXTRACT_PROMPT.format(
        hint=hint,
        title=section.title,
        content=section.content[:4000],
    )

    log_info(f"  [Extractor] Extracting from '{section.title}' via {MODEL_EXTRACTOR}")
    throttle()
    try:
        response = client.chat.completions.create(
            model=MODEL_EXTRACTOR,
            messages=[{"role": "user", "content": prompt}],
            temperature=EXTRACTOR_TEMPERATURE,  # near-zero for deterministic extraction
            max_tokens=1000,
        )
        raw = response.choices[0].message.content.strip()
        # Strip any accidental markdown fences
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()

        parsed = json.loads(raw)
        if "error" in parsed:
            log_info(f"  [Extractor] No structured data in '{section.title}'")
            return None

        return ExtractedData.model_validate(parsed)

    except (json.JSONDecodeError, ValidationError) as exc:
        log_warning(f"  [Extractor] Parse error for '{section.title}': {exc}")
        return None
    except Exception as exc:
        log_warning(f"  [Extractor] API error for '{section.title}': {exc}")
        return None
