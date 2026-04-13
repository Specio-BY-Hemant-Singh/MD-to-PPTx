"""
config.py — Global constants, paths, model IDs, and API key loading.
All model choices are benchmark-justified (see MD_to_PPTX_Master_Plan.md).
"""
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

# ── Paths ─────────────────────────────────────────────────────────────────────
BASE_DIR          = Path(__file__).parent
ASSETS_DIR        = BASE_DIR / "assets"
SLIDE_MASTERS_DIR = ASSETS_DIR / "slide_masters"
OUTPUT_DIR        = BASE_DIR / "output"
TEMP_ASSETS_DIR   = BASE_DIR / "temp_assets"
TEST_CASES_DIR    = BASE_DIR / "tests" / "test_cases"

for _d in (OUTPUT_DIR, TEMP_ASSETS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ── NVIDIA NIM API ────────────────────────────────────────────────────────────
NVIDIA_API_KEY: str  = os.getenv("NVIDIA_API_KEY", "")
NVIDIA_BASE_URL: str = "https://integrate.api.nvidia.com/v1"

# ── Model IDs — chosen by benchmark score, not familiarity ───────────────────
# Orchestrator & Verifier
# τ²-bench Agentic Tool Use: 86.4% | AIME 2026: 89.2% | 256K ctx | Apache 2.0
MODEL_ORCHESTRATOR: str = "google/gemma-4-31b-it"

# Embedding + Semantic Dedup
# Confirmed working on this NIM key | requires input_type in extra_body
MODEL_EMBEDDER: str = "nvidia/llama-nemotron-embed-1b-v2"

# Content Importance Reranking (embedding-based cosine scoring)
# Same model as embedder — query vs passage cosine similarity as relevance score
MODEL_RERANKER: str = "nvidia/llama-nemotron-embed-1b-v2"

# Structured Data Extraction
# 120B MoE | 1M context | best reasoning model on NIM
MODEL_EXTRACTOR: str = "nvidia/nemotron-3-super-120b-a12b"

# Section Summarisation (async parallel)
# Top MT-Bench 70B | optimal speed/quality for parallel compression
MODEL_SUMMARIZER: str = "meta/llama-3.1-70b-instruct"

# ── NVIDIA NIM rate limiting ───────────────────────────────────────────────────
NVIDIA_MAX_RPM: int = 40      # free tier hard cap
SUMMARIZER_CONCURRENCY: int = 6  # max parallel llama-3.1-70b calls

# ── Orchestrator settings ─────────────────────────────────────────────────────
ORCHESTRATOR_TEMPERATURE: float = 0.3
ORCHESTRATOR_MAX_TOKENS:  int   = 6000
ORCHESTRATOR_THINKING_BUDGET: int = 2000  # reasoning tokens before each tool call

VERIFIER_TEMPERATURE: float = 0.1
VERIFIER_MAX_TOKENS:  int   = 2000
VERIFIER_THINKING_BUDGET: int = 1500

# ── Specialist settings ───────────────────────────────────────────────────────
EMBEDDER_DEDUP_THRESHOLD_DEFAULT: float = 0.88
EXTRACTOR_TEMPERATURE: float = 0.05
SUMMARIZER_TEMPERATURE: float = 0.25

# ── Slide constraints ─────────────────────────────────────────────────────────
SLIDE_MIN: int = 10
SLIDE_MAX: int = 15
MAX_BULLETS: int = 5
MAX_WORDS_PER_BULLET: int = 12
MAX_INPUT_SIZE_BYTES: int = 5 * 1024 * 1024  # 5 MB

# ── Brand defaults (overridden at runtime via master extraction) ───────────────
BRAND_COLORS = ["#004C97", "#00A0E3", "#7DC242", "#F7941D", "#ED1C24", "#8B5CF6"]
BRAND_PRIMARY    = BRAND_COLORS[0]
BRAND_SECONDARY  = BRAND_COLORS[1]
ACCENT_COLOR     = BRAND_COLORS[2]
TEXT_DARK        = "#1A1A2E"
TEXT_MUTED       = "#6B7280"
BACKGROUND_COLOR = "#FFFFFF"
FONT_FAMILY      = "Calibri"

# ── Chart / infographic constants ─────────────────────────────────────────────
CHART_DPI       = 150
CHART_SIZE      = (10, 5.5)
INFOGRAPHIC_DPI = 300
