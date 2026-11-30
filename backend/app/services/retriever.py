"""Hybrid retriever: BM25 keyword search + vector similarity, fused with RRF."""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

from rank_bm25 import BM25Okapi

from app.services.embeddings import get_embedding_provider
from app.services.vector_store import query_vectors

logger = logging.getLogger(__name__)


@dataclass
class RetrievedChunk:
    text: str
    document_id: str
    filename: str
    page_number: int
    score: float


def _reciprocal_rank_fusion(
    ranked_lists: list[list[dict]],
    k: int = 60,
) -> list[dict]:
    """Merge multiple ranked lists using Reciprocal Rank Fusion.

    Each item is identified by its 'id' key.  Returns a combined list
    sorted by descending RRF score.
    """
    scores: dict[str, float] = {}
    items: dict[str, dict] = {}

    for ranked in ranked_lists:
        for rank, item in enumerate(ranked, start=1):
            item_id = item["id"]
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + rank)
            items[item_id] = item

    sorted_ids = sorted(scores, key=lambda x: scores[x], reverse=True)
    result = []
    for item_id in sorted_ids:
        entry = items[item_id].copy()
        entry["rrf_score"] = scores[item_id]
        result.append(entry)

    return result


def _bm25_search(
    query: str,
    corpus: list[dict],
    top_k: int = 10,
) -> list[dict]:
    """Run BM25 keyword search over a corpus of dicts with 'text' field."""
    if not corpus:
        return []

    tokenized_corpus = [doc["text"].lower().split() for doc in corpus]
    bm25 = BM25Okapi(tokenized_corpus)

    tokenized_query = query.lower().split()
    scores = bm25.get_scores(tokenized_query)

    scored = list(zip(range(len(corpus)), scores))
    scored.sort(key=lambda x: x[1], reverse=True)

    results = []
    for idx, score in scored[:top_k]:
        if score > 0:
            entry = corpus[idx].copy()
            entry["bm25_score"] = float(score)
            results.append(entry)

    return results


async def hybrid_retrieve(
    user_id: str,
    query: str,
    n_results: int = 6,
    document_ids: list[str] | None = None,
) -> list[RetrievedChunk]:
    """Hybrid retrieval: vector similarity + BM25, merged with RRF.

    1. Embed the query and retrieve top-N from ChromaDB (vector search).
    2. Use the vector results as the BM25 corpus and re-rank with keywords.
    3. Fuse both rankings with Reciprocal Rank Fusion.
    """
    provider = get_embedding_provider()
    query_emb = provider.embed_query(query)

    # Cast a wider net for the vector search, then narrow with BM25+RRF
    vector_top_k = max(n_results * 3, 20)
    vector_hits = query_vectors(
        user_id=user_id,
        query_embedding=query_emb,
        n_results=vector_top_k,
        document_ids=document_ids,
    )

    if not vector_hits:
        return []

    # BM25 over the vector-retrieved corpus
    bm25_hits = _bm25_search(query, vector_hits, top_k=vector_top_k)

    # RRF fusion
    fused = _reciprocal_rank_fusion([vector_hits, bm25_hits])

    # Return top N as RetrievedChunk
    results: list[RetrievedChunk] = []
    for hit in fused[:n_results]:
        meta = hit.get("metadata", {})
        results.append(
            RetrievedChunk(
                text=hit["text"],
                document_id=meta.get("document_id", ""),
                filename=meta.get("filename", ""),
                page_number=meta.get("page_number", 0),
                score=hit.get("rrf_score", 0.0),
            )
        )

    return results
