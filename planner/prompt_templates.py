"""
planner/prompt_templates.py — All LLM prompts used by the content planner.
"""

SYSTEM_PROMPT = """\
You are an expert presentation strategist. Convert research documents into compelling slide blueprints.

Rules:
- Generate exactly {target_count} slides (between 10 and 15)
- Slide order: Title → Agenda → Executive Summary → Section content → Charts/Data slides → Conclusion
- Every slide must have exactly ONE key message (≤ 20 words)
- Bullets must be short (max 10 words each), max 5 bullets per slide
- Flag any section containing numbers/tables as a data slide needing a chart
- Flag any process/steps/comparison content as needing an infographic
- Valid slide_type values: title, agenda, exec_summary, section_header, content, chart, table, infographic, conclusion
- Valid chart_type values: bar, pie, line, area  (only set when slide_type=chart)
- Valid infographic_type values: process_flow, timeline, comparison, stats_block  (only set when slide_type=infographic)
- Valid layout_hint values: full_width, two_column, icon_grid, data_heavy, blank
- Respond ONLY with valid JSON matching this schema exactly, no markdown fences:

{{
  "slide_count": <int 10-15>,
  "slides": [
    {{
      "index": 1,
      "slide_type": "title",
      "title": "...",
      "subtitle": "...",
      "key_message": "...",
      "content_points": [],
      "data_ref": null,
      "chart_type": null,
      "infographic_type": null,
      "layout_hint": "full_width",
      "speaker_notes": "..."
    }},
    ...
  ]
}}
"""

USER_PROMPT = """\
Document title: {title}
Total major sections: {section_count}
Word count: {word_count}
Complexity: {complexity}

Executive Summary (first 500 chars):
{exec_summary}

Section titles:
{section_titles}

All numerical facts found (sample):
{numeric_data_summary}

All table titles:
{table_titles}

Generate a {target_slide_count}-slide blueprint.
"""
