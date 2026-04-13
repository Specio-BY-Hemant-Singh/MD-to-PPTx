"""
tests/test_parser.py — Unit tests for the Markdown parser.
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from parser.md_parser import parse_markdown, _extract_numbers, _parse_all_tables


SIMPLE_MD = """# My Report

This is an intro paragraph.

## Section One

Some content with $6.6B invested and 42% growth.

| Header A | Header B |
|---|---|
| Row 1    | 100      |
| Row 2    | 200      |

## Section Two

Another section with bullet points:
- Point one
- Point two
- Point three
"""


def test_parse_basic(tmp_path):
    md = tmp_path / "test.md"
    md.write_text(SIMPLE_MD, encoding="utf-8")
    doc = parse_markdown(str(md))
    assert doc.title == "My Report"
    assert len(doc.sections) >= 2
    assert doc.word_count > 10


def test_tables(tmp_path):
    md = tmp_path / "test.md"
    md.write_text(SIMPLE_MD, encoding="utf-8")
    doc = parse_markdown(str(md))
    assert len(doc.all_tables) >= 1
    assert doc.all_tables[0].headers == ["Header A", "Header B"]


def test_numbers():
    from parser.md_parser import _extract_numbers
    class Dummy:
        pass
    text = "Revenue grew to $6.6B in 2023, a 42% increase over the prior year."
    nums = _extract_numbers(text)
    values = [n.value for n in nums]
    assert any("6.6" in v for v in values)


def test_complexity(tmp_path):
    md = tmp_path / "test.md"
    md.write_text(SIMPLE_MD * 10, encoding="utf-8")
    doc = parse_markdown(str(md))
    assert doc.estimated_complexity in ("low", "medium", "high")


def test_empty_file(tmp_path):
    md = tmp_path / "empty.md"
    md.write_text("", encoding="utf-8")
    from utils.error_handler import FileValidationError
    from utils.file_validator import validate_input_file
    with pytest.raises(FileValidationError):
        validate_input_file(str(md))
