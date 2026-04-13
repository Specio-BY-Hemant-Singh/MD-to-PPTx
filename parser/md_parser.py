"""
parser/md_parser.py — Converts raw Markdown into a structured ParsedDocument.
Each Section carries a stable string `id` (slugified title) so the Gemma 4
orchestrator can reference sections by ID in its tool calls.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional
import mistune
import uuid

from utils.logger import log_info, log_warning
from config import MAX_INPUT_SIZE_BYTES


# ── Data models ────────────────────────────────────────────────────────────────

@dataclass
class TableData:
    title: str
    headers: List[str]
    rows: List[List[str]]


@dataclass
class NumericFact:
    value: str           # e.g. "$6.6B"
    context: str         # surrounding sentence


@dataclass
class Section:
    level: int           # H1=1, H2=2, H3=3
    title: str
    content: str         # raw text (non-heading lines)
    id: str = field(default_factory=lambda: "")  # slugified title — set in _build_sections
    subsections: List["Section"] = field(default_factory=list)
    tables: List[TableData] = field(default_factory=list)
    numbers: List[NumericFact] = field(default_factory=list)
    lists: List[List[str]] = field(default_factory=list)


@dataclass
class ParsedDocument:
    title: str
    subtitle: str
    toc: List[str]
    executive_summary: str
    sections: List[Section]
    all_tables: List[TableData]
    all_numeric_data: List[NumericFact]
    word_count: int
    estimated_complexity: str   # "low" | "medium" | "high"

    def get_section(self, section_id: str) -> Optional['Section']:
        """Look up a Section by its stable string id (used by orchestrator)."""
        for s in self._iter_all_sections():
            if s.id == section_id:
                return s
        return None

    def _iter_all_sections(self):
        """Depth-first iteration over all sections including nested."""
        def _recurse(secs):
            for s in secs:
                yield s
                yield from _recurse(s.subsections)
        yield from _recurse(self.sections)

    def all_section_ids(self) -> List[str]:
        return [s.id for s in self._iter_all_sections()]


# ── Regex helpers ──────────────────────────────────────────────────────────────

_NUMBER_RE = re.compile(
    r'[\$€£]?\d[\d,\.]*\s*(?:billion|million|trillion|%|USD|EUR)?',
    re.IGNORECASE
)

_TABLE_RE = re.compile(
    r'(?m)^(\|.+\|\s*\n)((?:\|[-:| ]+\|\s*\n))((?:\|.+\|\s*\n?)+)'
)

_HEADING_RE = re.compile(r'^(#{1,6})\s+(.*)', re.MULTILINE)


def _make_id(title: str, seen: set) -> str:
    """Stable, URL-safe section ID from title. De-duplicates with a counter."""
    slug = re.sub(r'[^\w]+', '_', title.lower()).strip('_')[:60] or 'section'
    base = slug
    count = 1
    while slug in seen:
        slug = f"{base}_{count}"
        count += 1
    seen.add(slug)
    return slug

_SECTION_IDS_SEEN: set = set()  # reset per document in parse_markdown


# ── Public API ─────────────────────────────────────────────────────────────────

def parse_markdown(path: str) -> ParsedDocument:
    """
    Main entry point.  Reads *path* and returns a fully populated ParsedDocument.
    For files >2 MB the document is chunked by major sections.
    """
    import os
    global _SECTION_IDS_SEEN
    _SECTION_IDS_SEEN = set()   # reset per document
    size = os.path.getsize(path)
    log_info(f"Reading {path!r}  ({size/1024:.1f} KB)")

    with open(path, encoding="utf-8", errors="replace") as fh:
        raw = fh.read()

    # Normalise line endings
    raw = raw.replace("\r\n", "\n").replace("\r", "\n")
    # Strip HTML tags
    raw = re.sub(r'<[^>]+>', '', raw)

    if size > 2 * 1024 * 1024:
        log_warning("File >2 MB — chunked processing enabled.")
        return _parse_large(raw)

    return _build_document(raw)


# ── Internal helpers ──────────────────────────────────────────────────────────

def _build_document(text: str) -> ParsedDocument:
    lines = text.splitlines()
    headings = list(_HEADING_RE.finditer(text))

    title, subtitle = _extract_title(lines, headings)
    toc = _extract_toc(text)
    sections = _build_sections(text, headings)
    executive_summary = _find_exec_summary(sections, text)

    all_tables = _parse_all_tables(text)
    all_numeric = _extract_numbers(text)

    wc = len(text.split())
    complexity = _estimate_complexity(wc, len(sections), len(all_tables))

    return ParsedDocument(
        title=title,
        subtitle=subtitle,
        toc=toc,
        executive_summary=executive_summary,
        sections=sections,
        all_tables=all_tables,
        all_numeric_data=all_numeric,
        word_count=wc,
        estimated_complexity=complexity,
    )


def _extract_title(lines: List[str], headings) -> tuple[str, str]:
    for line in lines:
        m = re.match(r'^#\s+(.*)', line)
        if m:
            title = m.group(1).strip()
            # subtitle: first non-empty, non-heading line after title
            for after in lines[lines.index(line) + 1:]:
                after = after.strip()
                if after and not after.startswith('#'):
                    return title, after
            return title, ""
    # fallback
    if lines:
        return lines[0].strip(), ""
    return "Untitled", ""


def _extract_toc(text: str) -> List[str]:
    """Return list of TOC link texts like [Section Name](#anchor)."""
    return re.findall(r'\[([^\]]+)\]\(#[^\)]+\)', text)


def _build_sections(text: str, headings) -> List[Section]:
    """
    Build a flat list of top-level sections (H1/H2) with nested subsections.
    H4+ are flattened to H3.
    """
    if not headings:
        # No headings at all -> single synthetic section
        sec = Section(level=1, title="Content", content=text)
        sec.id = _make_id(sec.title, _SECTION_IDS_SEEN)
        return [sec]

    sections: List[Section] = []
    for i, m in enumerate(headings):
        lvl = min(len(m.group(1)), 3)   # cap at H3
        title = m.group(2).strip()
        start = m.end()
        end = headings[i + 1].start() if i + 1 < len(headings) else len(text)
        content = text[start:end].strip()

        # Gather lists, tables, numbers from content
        sec = Section(
            level=lvl,
            title=title,
            content=_strip_tables(content),
            tables=_parse_all_tables(content),
            numbers=_extract_numbers(content),
            lists=_extract_lists(content),
        )
        sec.id = _make_id(title, _SECTION_IDS_SEEN)
        sections.append(sec)

    # Nest H3s under their nearest H2 parent (simple linear nesting)
    return _nest_sections(sections)


def _nest_sections(flat: List[Section]) -> List[Section]:
    """Move lower-level sections into their parent's subsections list."""
    result: List[Section] = []
    for sec in flat:
        if sec.level <= 2:
            result.append(sec)
        else:
            if result:
                result[-1].subsections.append(sec)
            else:
                result.append(sec)   # orphan H3
    return result


def _find_exec_summary(sections: List[Section], text: str) -> str:
    for s in sections:
        if re.search(r'executive\s+summary', s.title, re.IGNORECASE):
            return s.content[:800]
    # fallback: first two paragraphs
    paras = [p.strip() for p in text.split('\n\n') if p.strip() and not p.strip().startswith('#')]
    return '\n\n'.join(paras[:2])[:800]


def _parse_all_tables(text: str) -> List[TableData]:
    tables = []
    for i, m in enumerate(_TABLE_RE.finditer(text)):
        header_row = m.group(1)
        body = m.group(3)
        headers = [c.strip() for c in header_row.strip('|\n').split('|')]
        rows = []
        for line in body.strip().splitlines():
            cells = [c.strip() for c in line.strip('|\n').split('|')]
            if cells:
                rows.append(cells)
        tables.append(TableData(title=f"Table {i+1}", headers=headers, rows=rows))
    return tables


def _strip_tables(text: str) -> str:
    return _TABLE_RE.sub('', text)


def _extract_numbers(text: str) -> List[NumericFact]:
    facts = []
    sentences = re.split(r'(?<=[.!?])\s+', text)
    for sent in sentences:
        for m in _NUMBER_RE.finditer(sent):
            facts.append(NumericFact(value=m.group(), context=sent.strip()[:200]))
    return facts


def _extract_lists(text: str) -> List[List[str]]:
    """Return all bulleted/numbered list blocks."""
    lists = []
    current: List[str] = []
    for line in text.splitlines():
        if re.match(r'^\s*[-*+]\s+', line) or re.match(r'^\s*\d+\.\s+', line):
            current.append(re.sub(r'^\s*[-*+\d\.]+\s*', '', line).strip())
        else:
            if current:
                lists.append(current)
                current = []
    if current:
        lists.append(current)
    return lists


def _estimate_complexity(wc: int, sec_count: int, table_count: int) -> str:
    score = 0
    if wc > 3000:   score += 1
    if wc > 8000:   score += 1
    if sec_count > 5:  score += 1
    if table_count > 3: score += 1
    return {0: "low", 1: "low", 2: "medium", 3: "medium"}.get(score, "high")


def _parse_large(text: str) -> ParsedDocument:
    """
    For files >2 MB: split at H1/H2 boundaries and process each chunk.
    For files >10 MB: apply stratified sampling (first/middle/last 1/3 of chunks).
    Sections are capped at 80 to prevent orchestrator overload.
    """
    import os as _os
    VERY_LARGE_THRESHOLD = 10 * 1024 * 1024  # 10 MB
    MAX_SECTIONS = 80

    # Estimate size from text length (bytes ~ chars for ASCII-dominant content)
    is_very_large = len(text) > VERY_LARGE_THRESHOLD

    # Split at H1/H2 headings
    chunks = re.split(r'(?m)^(?=#{1,2}\s)', text)
    chunks = [c for c in chunks if c.strip()]

    # Stratified sampling for very large files
    if is_very_large and len(chunks) > 30:
        n = len(chunks)
        third = n // 3
        sampled = chunks[:third] + chunks[third:2*third:2] + chunks[2*third:]
        chunks = sampled
        log_warning(f"  Very large file: sampled {len(chunks)}/{n} chunks (stratified).")

    all_sections: List[Section] = []
    all_tables: List[TableData]  = []
    all_numeric: List[NumericFact] = []

    for chunk in chunks:
        if len(all_sections) >= MAX_SECTIONS:
            log_warning(f"  Section cap ({MAX_SECTIONS}) reached — skipping remaining chunks.")
            break
        headings = list(_HEADING_RE.finditer(chunk))
        secs = _build_sections(chunk, headings)
        all_sections.extend(secs)
        all_tables.extend(_parse_all_tables(chunk))
        all_numeric.extend(_extract_numbers(chunk))

    # Deduplicate tables by title
    seen = set()
    unique_tables = []
    for t in all_tables:
        if t.title not in seen:
            seen.add(t.title)
            unique_tables.append(t)

    # Cap numeric data (avoid bloat)
    all_numeric = all_numeric[:100]

    lines = text.splitlines()
    headings = list(_HEADING_RE.finditer(text[:50000]))  # only scan start for title
    title, subtitle = _extract_title(lines, headings)
    toc = _extract_toc(text[:20000])
    exec_sum = _find_exec_summary(all_sections, text[:30000])
    wc = len(text.split())
    complexity = _estimate_complexity(wc, len(all_sections), len(unique_tables))

    log_info(f"  Large file parsed: {len(all_sections)} sections, "
             f"{len(unique_tables)} tables, {len(all_numeric)} numeric facts")

    return ParsedDocument(
        title=title,
        subtitle=subtitle,
        toc=toc,
        executive_summary=exec_sum,
        sections=all_sections,
        all_tables=unique_tables,
        all_numeric_data=all_numeric,
        word_count=wc,
        estimated_complexity=complexity,
    )
