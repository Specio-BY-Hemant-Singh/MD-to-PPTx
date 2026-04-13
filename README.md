# MD → PPTX: Agentic Presentation Generator

> **Hackathon: Code EZ — Master of Agents**
> Converts Markdown research reports into professional PowerPoint presentations using a multi-agent AI pipeline.

---

## Quick Start

```bash
# 1. Setup
cd md_to_pptx
python -m venv venv
venv\Scripts\activate          # Windows
pip install -r requirements.txt

# 2. Configure
copy .env.example .env
# Add your keys to .env:
#   NVIDIA_API_KEY=nvapi-...
#   EXA_API_KEY=...

# 3. Run (single file)
python main.py -i "path/to/document.md" -o output/

# 4. Run (all test cases)
python run_all_tests.py

# 5. Run (quick 5-file batch)
python run_all_tests.py --quick
```

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    MD → PPTX Pipeline                        │
│                                                              │
│  MD File                                                     │
│     │                                                        │
│  Stage 1: Parse ──── md_parser.py                           │
│     │                (sections, tables, numeric facts)       │
│     │                                                        │
│  Stage 2: Orchestrate ─── gemma_orchestrator.py             │
│     │                     (Gemma 4 multi-agent loop)        │
│     │                                                        │
│     │   ┌──────────────────────────────────────────┐        │
│     │   │  Specialist Tools (called by Gemma 4)    │        │
│     │   │  • embed_sections (Nemotron-Embed-1B)    │        │
│     │   │  • rerank_sections (Nemotron-Embed-1B)   │        │
│     │   │  • extract_structured_data (Nemotron-120B│        │
│     │   │  • summarize_section (Llama-3.1-70B)     │        │
│     │   │  • exa_enrich_section (Exa AI search)    │        │
│     │   │  • design_template (TemplateDesigner)    │        │
│     │   │  • finalize_slide_plan                   │        │
│     │   └──────────────────────────────────────────┘        │
│     │                                                        │
│  Stage 2b: Verify ─── verifier.py (Gemma 4 QA gate)        │
│     │                                                        │
│  Stage 3: Generate Assets ─── pipeline._generate_assets()  │
│     │   • Charts (bar, donut, line, waterfall, treemap)     │
│     │   • Infographics (KPI, radial progress, flows)        │
│     │   • Table images                                       │
│     │   • Mini-charts for content slides                     │
│     │                                                        │
│  Stage 4: Build PPTX ─── pptx_builder.py                   │
│     │   • Hybrid Slide Master (FAQ Q2 compliant)            │
│     │   • Programmatic backgrounds per slide type           │
│     │   • Calibri font enforced on all text                 │
│     │   • Footer: slide number + document title             │
│     │                                                        │
│  Stage 5: Validate ─── validate_output()                    │
│     │   • Slide count in range (10–15)                      │
│     │   • No empty slides                                    │
│     │                                                        │
│  Output: PPTX + MD copied into output/{stem}/               │
└─────────────────────────────────────────────────────────────┘
```

---

## Key Design Decisions

### 1. Multi-Agent Orchestration (Gemma 4 as Master Agent)
Gemma 4 (`google/gemma-3-27b-it`) drives the pipeline via a tool-calling loop. It decides:
- Which domain the document belongs to (finance, tech, healthcare, energy, consulting)
- Which sections are `must_have` vs `optional`
- When to call Exa for web enrichment
- What slide types to assign to each section

### 2. Hybrid Slide Master (FAQ Q2 Compliance)
We load the provided `Template_Accenture Tech Acquisition Analysis.pptx` as the base `Presentation` object — inheriting its font/color theme tokens. Our programmatic geometric backgrounds are then applied as additional shapes on top. This satisfies the "mandatory Slide Master" requirement while keeping our visual layer 100% original code.

### 3. Domain-Aware Palettes
We detect 5 domains and apply distinct palettes:
- **Finance**: Deep navy `#0A2342` + cyan `#00ACC1`
- **Technology**: Dark `#0D1117` + purple `#6E40C9`
- **Healthcare**: Teal `#005F73` + amber `#EE9B00`
- **Energy**: Forest green `#1B4332` + mint `#52B788`
- **Consulting**: Charcoal `#1C1C1E` + gold `#FF9F0A`

### 4. Infographic-First Content Generation
Before placing bullets, content slides check:
1. Mini-chart available? → bullets LEFT + chart RIGHT (50/50 split)
2. Proportional data? → bullet bars alongside text
3. Otherwise → max 6 bullets (Guidelines: "max 6–8 lines")

### 5. Exa AI Research Enrichment (Free Tier Conservation)
Max 5 Exa API calls per run, chosen by Gemma 4 for sections with the most information gaps. Results are injected into the summarizer context.

### 6. Copyright-Free Visual Assets
Every geometric shape, chart, infographic, and background is generated programmatically via `python-pptx` and `matplotlib`. No external images, no commercial templates.

---

## Project Structure

```
md_to_pptx/
├── main.py                    # CLI entry point
├── pipeline.py                # Stage orchestration
├── run_all_tests.py           # Batch test runner (all 24 cases)
├── requirements.txt
├── config.py
├── assets/
│   ├── chart_generator.py     # Bar, donut, waterfall, sparkline, treemap
│   ├── infographic.py         # KPI rows, radial progress, process flows
│   ├── table_generator.py     # Styled table PNGs from markdown tables
│   └── slide_masters/
│       └── Template_Accenture Tech Acquisition Analysis.pptx  # Reference master
├── builder/
│   ├── pptx_builder.py        # Hybrid master + programmatic background builder
│   ├── template_designer.py   # 100% original programmatic template engine
│   ├── style_constants.py     # Typography / color constants (auto-updated by theme)
│   ├── layout_manager.py
│   ├── master_loader.py
│   └── slide_types/
│       ├── title_slide.py
│       ├── content_slide.py   # Infographic-first classification logic
│       ├── exec_summary_slide.py
│       ├── chart_slide.py
│       ├── table_slide.py
│       ├── infographic_slide.py
│       ├── agenda_slide.py
│       ├── section_slide.py
│       ├── conclusion_slide.py
│       └── helpers.py         # Calibri font enforcement on all text runs
├── orchestrator/
│   ├── gemma_orchestrator.py  # Gemma 4 tool-calling loop
│   ├── verifier.py            # Gemma 4 QA gate
│   └── exa_client.py          # Exa AI search (5-call free-tier guard)
├── specialists/
│   ├── embedder.py            # Nemotron-Embed-1B
│   ├── reranker.py            # Nemotron-Embed-1B cross-encoder
│   ├── extractor.py           # Nemotron-120B structured data extraction
│   └── summarizer.py          # Llama-3.1-70B parallel summarization
├── parser/
│   └── md_parser.py           # Markdown → ParsedDocument (large file support)
├── planner/
│   ├── content_planner.py     # Rule-based fallback planner
│   └── slide_schema.py        # SlidePlan / SlideSpec dataclasses
├── utils/
│   ├── logger.py
│   ├── error_handler.py
│   └── file_validator.py
└── tests/
    ├── test_parser.py
    ├── test_builder.py
    └── test_planner.py
```

---

## Models Used (NVIDIA API)

| Model | Role |
|---|---|
| `google/gemma-3-27b-it` | Master orchestrator agent |
| `nvidia/nemotron-3-super-120b-a12b` | Structured data extraction |
| `meta/llama-3.1-70b-instruct` | Section summarization (parallel) |
| `nvidia/llama-nemotron-embed-1b-v2` | Section embedding + reranking |

---

## Output Format

Each generated presentation is saved as:
```
output/{document-stem}/
├── {document-stem}.pptx    # Generated presentation (10–15 slides)
└── {document-stem}.md      # Source document copy (Brief requirement)
```

---

## Test Cases

Run `python run_all_tests.py` to validate all 24 provided test cases.
Results are saved to `results.json`.

### Running Individual Tests
```bash
# Finance domain
python main.py -i "../Test Cases/CREDIT CARD MARKET ENTRY STRATEGY FOR INDONESIA-20250901-074759.md" -o output/

# Technology domain  
python main.py -i "../Test Cases/Accenture Tech Acquisition Analysis.md" -o output/

# Healthcare domain
python main.py -i "../Test Cases/Clinical Trial Diversity Mandates FDA Requirements vs Economics.md" -o output/
```

---

## Dependencies

```
python-pptx     # PPTX generation
matplotlib      # Chart + infographic rendering
mistune         # Markdown parsing
requests        # Exa API calls
python-dotenv   # Environment variable management
rich            # CLI output formatting
pytest          # Test suite
```

---

## Judging Criteria Alignment

| Criterion | Weight | Our Approach |
|---|---|---|
| Visual Quality | 30% | Domain-aware palettes, per-layout backgrounds, KPI cards, process flows |
| Code Quality & Agentic Dev | 30% | Gemma 4 multi-agent loop, specialist tools, clean modular codebase |
| Chart & Table Generation | 15% | 8 chart types, table PNGs, auto mini-charts alongside bullets |
| Content Coverage | 15% | Embedding + reranking for must_have/include/optional classification |
| Innovation | 10% | Hybrid Slide Master, infographic-first classification, Exa enrichment |
