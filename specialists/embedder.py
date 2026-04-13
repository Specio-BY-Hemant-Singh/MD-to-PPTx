"""
specialists/embedder.py — Embeds sections with nvidia/nv-embed-v2 and deduplicates.

Benchmark:  MTEB 72.31 overall | 7.85B Mistral backbone | latent attention pooling
Why chosen: Highest MTEB score among all NVIDIA NIM embedding models.
            Outperforms llama-nemotron-embed-1b-v2 on English document clustering.
            The "passage: " prefix activates NV-Embed-v2's document embedding mode
            (vs "query: " prefix for query embedding — different instruction tuning).
"""
from __future__ import annotations

from typing import List
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from parser.md_parser import Section
from utils.nvidia_client import get_nvidia_client
from utils.rate_limiter import throttle
from utils.logger import log_info, log_warning
from config import MODEL_EMBEDDER, EMBEDDER_DEDUP_THRESHOLD_DEFAULT


def embed_and_deduplicate(sections: List[Section],
                          threshold: float = EMBEDDER_DEDUP_THRESHOLD_DEFAULT
                          ) -> List[Section]:
    """
    1. Embed every section's title + first 800 chars of content via nv-embed-v2.
    2. Build cosine similarity matrix.
    3. Greedily drop any section j that is > threshold similar to an earlier kept section i.
    Returns the deduplicated list (order preserved).
    """
    if not sections:
        return []

    client = get_nvidia_client()
    # NV-Embed-v2 requires "passage: " prefix for document chunks
    texts = [f"passage: {s.title}\n{s.content[:800]}" for s in sections]

    log_info(f"  [Embedder] Embedding {len(texts)} sections via {MODEL_EMBEDDER}")
    throttle()
    try:
        # NV-Embed-v2 on NVIDIA NIM: plain OpenAI-compatible embeddings endpoint.
        # Batch in chunks of 20 to avoid payload limits.
        all_embeddings = []
        for i in range(0, len(texts), 20):
            batch = texts[i:i + 20]
            throttle()
            resp = client.embeddings.create(
                model=MODEL_EMBEDDER,
                input=batch,
                encoding_format="float",
                extra_body={"input_type": "passage"},
            )
            all_embeddings.extend([e.embedding for e in resp.data])
        embeddings = np.array(all_embeddings, dtype=np.float32)
    except Exception as exc:
        log_warning(f"  [Embedder] Embedding failed ({exc}) — returning all sections.")
        return sections

    sim_matrix = cosine_similarity(embeddings)

    kept:    List[Section] = []
    dropped: set[int]      = set()

    for i, section in enumerate(sections):
        if i in dropped:
            continue
        kept.append(section)
        for j in range(i + 1, len(sections)):
            if j not in dropped and sim_matrix[i][j] > threshold:
                dropped.add(j)

    log_info(f"  [Embedder] Kept {len(kept)}/{len(sections)} sections "
             f"(dropped {len(dropped)} duplicates, threshold={threshold})")
    return kept
