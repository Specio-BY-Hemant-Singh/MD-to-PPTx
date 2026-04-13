"""
orchestrator/tools.py — Tool definitions passed to Gemma 4's function-calling interface.
These JSON schemas define the five tools the orchestrator can invoke.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "embed_sections",
            "description": (
                "Embed all document sections and deduplicate semantically similar ones. "
                "Use this FIRST before any other tool. Choose dedup_threshold between "
                "0.85 (very aggressive dedup) and 0.92 (only near-identical sections)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "section_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of all section IDs to embed.",
                    },
                    "dedup_threshold": {
                        "type": "number",
                        "description": (
                            "Cosine similarity threshold for dedup. "
                            "Use 0.88 for standard docs, 0.92 for highly repetitive reports."
                        ),
                    },
                },
                "required": ["section_ids", "dedup_threshold"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "rerank_sections",
            "description": (
                "Score each section's importance for an executive presentation. "
                "Returns sections labeled must_have, include, or optional. "
                "Write a specific, domain-aware query — not generic text."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "section_ids": {
                        "type": "array",
                        "items": {"type": "string"},
                    },
                    "query": {
                        "type": "string",
                        "description": (
                            "Relevance query. Make it domain-specific "
                            "(e.g. 'key financial metrics and strategic outcomes in an M&A analysis')."
                        ),
                    },
                },
                "required": ["section_ids", "query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "extract_structured_data",
            "description": (
                "Extract chart-ready JSON from a section containing numerical or tabular data. "
                "Only call for sections that actually contain numbers or tables."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "section_id": {"type": "string"},
                    "extraction_hint": {
                        "type": "string",
                        "description": (
                            "What kind of data you expect "
                            "(e.g. 'time series of acquisition counts by year', "
                            "'market share by region for a pie chart'). "
                            "Be specific — this is injected directly into the extraction prompt."
                        ),
                    },
                },
                "required": ["section_id", "extraction_hint"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "summarize_section",
            "description": (
                "Compress a section into slide-ready bullets. "
                "Set bullet_count based on importance (must_have→5, include→4, optional→3). "
                "Write a specific emphasis for each section."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "section_id": {"type": "string"},
                    "importance": {
                        "type": "string",
                        "enum": ["must_have", "include", "optional"],
                    },
                    "bullet_count": {
                        "type": "integer",
                        "minimum": 2,
                        "maximum": 5,
                    },
                    "emphasis": {
                        "type": "string",
                        "description": (
                            "What aspect to emphasize "
                            "(e.g. 'financial metrics', 'strategic rationale', 'risk factors'). "
                            "Derive this from the section title and content."
                        ),
                    },
                },
                "required": ["section_id", "importance", "bullet_count", "emphasis"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "finalize_slide_plan",
            "description": (
                "Called once all sections are processed. "
                "Assemble the complete SlidePlan JSON from all collected outputs."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "slide_plan": {
                        "type": "object",
                        "description": "Complete SlidePlan matching the SlidePlan JSON schema.",
                    },
                },
                "required": ["slide_plan"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "exa_enrich_section",
            "description": (
                "Perform a semantic web search via Exa AI to enrich a section with recent, "
                "factual context not present in the document. "
                "IMPORTANT — FREE TIER: Use at most 5 times per document run. "
                "Only call when a section contains: unverified market figures, bare claims "
                "without citations, or topics where recency is critical (past 12 months). "
                "Do NOT call for generic background sections. "
                "Formulate query as a natural language statement, not keyword strings."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "section_id": {"type": "string"},
                    "query": {
                        "type": "string",
                        "description": (
                            "Natural language query to search (e.g. "
                            "'Indonesia credit card market penetration rate 2024 2025'). "
                            "Be specific — include year, domain, and metric."
                        ),
                    },
                    "max_results": {
                        "type": "integer",
                        "description": "Number of results (1–3). Default: 2. Keep low to conserve quota.",
                    },
                },
                "required": ["section_id", "query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "design_template",
            "description": (
                "Generate a 100% original, programmatic PPTX template for this document. "
                "MUST be called once at the very start, BEFORE finalize_slide_plan. "
                "Analyzes the document domain and tone, then creates a unique branded "
                "slide master with custom colors, geometric accents, and layouts — "
                "no existing templates used, no copyright risk. "
                "Domains: 'finance', 'technology', 'healthcare', 'energy', 'consulting', 'default'."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "domain": {
                        "type": "string",
                        "enum": ["finance", "technology", "healthcare", "energy", "consulting", "default"],
                        "description": "Document domain — drives the color palette and visual style.",
                    },
                    "tone": {
                        "type": "string",
                        "enum": ["professional", "vibrant", "minimal", "dark"],
                        "description": (
                            "Presentation tone. Use 'professional' for formal reports, "
                            "'dark' for tech/startup contexts, 'minimal' for consulting, "
                            "'vibrant' for marketing/product."
                        ),
                    },
                    "palette_hint": {
                        "type": "string",
                        "description": "Optional hex color override for primary brand color (e.g. '#0A2342').",
                    },
                },
                "required": ["domain", "tone"],
            },
        },
    },
]
