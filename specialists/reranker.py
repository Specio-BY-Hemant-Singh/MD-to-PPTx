"""
specialists/reranker.py — Ranks section importance using embedding-based cosine scoring.

Original plan: nvidia/llama-nemotron-rerank-1b-v2 (dedicated calibrated reranker).
Adaptation:    No dedicated reranker endpoint available on this NIM tier.
               Using nvidia/llama-nemotron-embed-1b-v2 to embed both the query
               and each passage, then computing cosine similarity as the relevance score.
               Logit scores are replaced with cosine similarity scores (0–1).
               Labels (must_have / include / optional) use the same percentile thresholds.

Architecture note: Gemma 4 still writes the domain-specific query — the query quality
matters just as much for embedding-based scoring as for a dedicated reranker.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from parser.md_parser import Section
from utils.nvidia_client import get_nvidia_client
from utils.rate_limiter import throttle
from utils.logger import log_info, log_warning
from config import MODEL_RERANKER


@dataclass
class ScoredSection:
    section: Section
    score: float
    importance: str   # "must_have" | "include" | "optional"


def _embed_with_type(client, texts: List[str], model: str,
                     input_type: str = "passage") -> np.ndarray:
    """Batch-embed texts using the NIM embeddings endpoint with specified input_type."""
    all_embs = []
    for i in range(0, len(texts), 20):
        batch = texts[i:i + 20]
        throttle()
        try:
            resp = client.embeddings.create(
                model=model,
                input=batch,
                encoding_format="float",
                extra_body={"input_type": input_type},
            )
            all_embs.extend([e.embedding for e in resp.data])
        except Exception as exc:
            log_warning(f"  [Reranker] Embed batch failed ({exc}) — using zeros.")
            all_embs.extend([[0.0] * 2048] * len(batch))
    return np.array(all_embs, dtype=np.float32)


def rerank_with_nemotron(sections: List[Section],
                         query: str) -> List[ScoredSection]:
    """
    Embed query + section passages with llama-nemotron-embed-1b-v2,
    then score each section by cosine similarity to the query.
    Returns sections sorted by score desc, labelled must_have/include/optional.
    """
    if not sections:
        return []

    client = get_nvidia_client()
    log_info(f"  [Reranker] Scoring {len(sections)} sections via {MODEL_RERANKER}")

    # Embed query (use 'query' input_type for asymmetric models)
    query_emb = _embed_with_type(client, [query], MODEL_RERANKER, "query")   # shape (1, D)

    # Embed passages (use 'passage' input_type)
    passages = [f"{s.title}: {s.content[:800]}" for s in sections]
    passage_embs = _embed_with_type(client, passages, MODEL_RERANKER, "passage")   # shape (N, D)

    # Cosine similarity between query and each passage
    if query_emb.shape[-1] != passage_embs.shape[-1] or passage_embs.shape[0] == 0:
        log_warning("  [Reranker] Embedding dimension mismatch — uniform importance.")
        return [ScoredSection(s, 0.5, "include") for s in sections]

    scores_arr = cosine_similarity(query_emb, passage_embs)[0]   # shape (N,)
    scores = [float(s) for s in scores_arr]

    # Assign importance via 33rd/66th percentile
    p33, p66 = float(np.percentile(scores, 33)), float(np.percentile(scores, 66))
    result: List[ScoredSection] = []
    for section, score in zip(sections, scores):
        importance = (
            "must_have" if score >= p66 else
            "include"   if score >= p33 else
            "optional"
        )
        result.append(ScoredSection(section=section, score=score, importance=importance))

    result.sort(key=lambda x: x.score, reverse=True)
    log_info(f"  [Reranker] {sum(1 for s in result if s.importance=='must_have')} must_have / "
             f"{sum(1 for s in result if s.importance=='include')} include / "
             f"{sum(1 for s in result if s.importance=='optional')} optional")
    return result
