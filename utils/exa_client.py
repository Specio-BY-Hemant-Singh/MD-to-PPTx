"""
utils/exa_client.py — Exa AI semantic search client (FREE TIER, use sparingly).

Free tier: ~1000 searches/month. The orchestrator is instructed to cap at 5 calls/doc.
Exa neural search finds semantically relevant recent content for a given query —
far better than keyword search for conceptual/market/research queries.

Usage pattern:
    context = exa_enrich(query="Indonesia credit card market penetration 2024",
                         section_id="market_overview", max_results=3)
    # context.snippets → list of {title, url, highlights}
    # inject into summarizer for richer, cited bullets
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import List, Optional

import requests
from dotenv import load_dotenv

from utils.logger import log_info, log_warning

load_dotenv()

EXA_API_KEY = os.getenv("EXA_API_KEY", "")
EXA_BASE_URL = "https://api.exa.ai"

# Safety counter — module-level, reset per pipeline run
_calls_this_run: int = 0
EXA_MAX_CALLS_PER_RUN: int = 5  # free tier conservation


@dataclass
class ExaSnippet:
    title: str
    url: str
    highlights: List[str] = field(default_factory=list)
    published_date: Optional[str] = None

    def as_context_text(self) -> str:
        """Format for injection into summarizer prompt."""
        hi = " ".join(self.highlights[:2]) if self.highlights else ""
        return f"[Source: {self.title} ({self.url})] {hi}"


@dataclass
class WebContext:
    section_id: str
    query: str
    snippets: List[ExaSnippet] = field(default_factory=list)

    def as_context_block(self) -> str:
        if not self.snippets:
            return ""
        lines = [f"\n--- WEB CONTEXT (query: {self.query!r}) ---"]
        for s in self.snippets:
            lines.append(s.as_context_text())
        lines.append("---\n")
        return "\n".join(lines)


def exa_enrich(query: str,
               section_id: str,
               max_results: int = 3,
               start_published_date: Optional[str] = None,
               include_domains: Optional[List[str]] = None) -> WebContext:
    """
    Run a neural semantic search on Exa. Returns a WebContext with up to
    max_results snippets for injection into the summarizer prompt.

    Conservation rules (enforced here):
    - Hard cap of EXA_MAX_CALLS_PER_RUN per pipeline run
    - max_results clamped to 5
    - Returns empty WebContext gracefully if key missing or cap exceeded
    """
    global _calls_this_run

    ctx = WebContext(section_id=section_id, query=query)

    if not EXA_API_KEY:
        log_warning("  [Exa] EXA_API_KEY not set — skipping enrichment.")
        return ctx

    if _calls_this_run >= EXA_MAX_CALLS_PER_RUN:
        log_warning(f"  [Exa] Cap reached ({EXA_MAX_CALLS_PER_RUN}/run) — skipping '{query[:50]}'.")
        return ctx

    max_results = min(max_results, 5)
    payload: dict = {
        "query": query,
        "type": "neural",
        "numResults": max_results,
        "highlights": {"numSentences": 2, "highlightsPerUrl": 1},
        "useAutoprompt": True,
    }
    if start_published_date:
        payload["startPublishedDate"] = start_published_date
    if include_domains:
        payload["includeDomains"] = include_domains

    headers = {
        "x-api-key": EXA_API_KEY,
        "Content-Type": "application/json",
    }

    log_info(f"  [Exa] Searching: {query!r} (call {_calls_this_run + 1}/{EXA_MAX_CALLS_PER_RUN})")
    try:
        resp = requests.post(
            f"{EXA_BASE_URL}/search",
            headers=headers,
            json=payload,
            timeout=15,
        )
        resp.raise_for_status()
        _calls_this_run += 1

        data = resp.json()
        for r in data.get("results", []):
            highlights = []
            for h in r.get("highlights", []):
                if isinstance(h, str):
                    highlights.append(h)
                elif isinstance(h, list):
                    highlights.extend(h)
            ctx.snippets.append(ExaSnippet(
                title=r.get("title", ""),
                url=r.get("url", ""),
                highlights=highlights[:2],
                published_date=r.get("publishedDate"),
            ))

        log_info(f"  [Exa] Got {len(ctx.snippets)} results for '{query[:40]}'")

    except Exception as exc:
        log_warning(f"  [Exa] Search failed ({exc}) — continuing without enrichment.")

    return ctx


def reset_call_counter() -> None:
    """Call at the start of each pipeline run to reset the conservation counter."""
    global _calls_this_run
    _calls_this_run = 0
