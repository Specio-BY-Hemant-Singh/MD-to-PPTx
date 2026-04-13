"""
orchestrator/prompt_builder.py — Builds the initial user message sent to Gemma 4.
Gemma 4 reads this and decides how to orchestrate the specialists.
"""
from __future__ import annotations

from parser.md_parser import ParsedDocument


def build_doc_context(doc: ParsedDocument) -> str:
    """
    Serialise the ParsedDocument into a structured text block for Gemma 4.
    Includes title, word count, complexity, all section IDs + titles,
    any known tables, and a sample of raw numeric facts.
    """
    section_lines = "\n".join(
        f"  - id={s.id!r}  level=H{s.level}  title={s.title!r}"
        f"  has_tables={bool(s.tables)}  has_numbers={bool(s.numbers)}"
        for s in doc._iter_all_sections()
    )

    table_lines = "\n".join(
        f"  - {t.title}: cols={t.headers[:4]}"
        for t in doc.all_tables[:10]
    ) or "  (none)"

    numeric_sample = "\n".join(
        f"  - {n.value}: {n.context[:60]}"
        for n in doc.all_numeric_data[:15]
    ) or "  (none)"

    return f"""\
=== DOCUMENT OVERVIEW ===
Title:       {doc.title}
Subtitle:    {doc.subtitle or '(none)'}
Word count:  {doc.word_count}
Complexity:  {doc.estimated_complexity}
TOC items:   {len(doc.toc)}

=== SECTIONS (all IDs for tool calls) ===
{section_lines}

=== TABLES DETECTED ===
{table_lines}

=== NUMERIC FACTS SAMPLE ===
{numeric_sample}

=== EXECUTIVE SUMMARY (first 400 chars) ===
{doc.executive_summary[:400]}

---
Begin orchestration now. Call embed_sections first with ALL section IDs.
"""
