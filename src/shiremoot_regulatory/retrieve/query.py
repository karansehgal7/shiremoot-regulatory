"""
query.py
========

R3 scope: top-k retrieve API composing chunking + embedding + FAISS
search + MMR reranking into a single :func:`query` surface.

The return type :class:`RetrievalResult` carries the full provenance
chain — canonical section-id, chunk text, similarity score, plus
optional enriched metadata — so the SMF-side reviewer can audit WHY
each result surfaced, not just what was returned.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from shiremoot_regulatory.normalize.metadata import EnrichedMetadata
from shiremoot_regulatory.retrieve.reranker import DEFAULT_LAMBDA, mmr_rerank
from shiremoot_regulatory.retrieve.vector_store import SearchHit, VectorStore

if TYPE_CHECKING:
    from shiremoot_regulatory.retrieve.embeddings import Embedder

#: Default fan-out for the vector-store pre-rerank step. Larger pools
#: give MMR a wider diversity choice at the cost of more embedding
#: inner-products; 4x the post-rerank top_k is a practical baseline.
_RERANK_POOL_MULTIPLIER: Final[int] = 4

#: Minimum fan-out even when top_k * multiplier would be smaller.
_MIN_RERANK_POOL: Final[int] = 16


@dataclass(frozen=True)
class RetrievalResult:
    """A single retrieve() result with full provenance for SMF audit.

    ``enriched_metadata`` is ``None`` when the caller has not supplied
    per-section enrichment (e.g. during R3 baseline with raw section
    strings). R5 GRPO integration populates it so the reward verifier
    can tier-weight a retrieval against the SS1/23 CRITICAL / MATERIAL
    / MODERATE / IMMATERIAL thresholds.
    """

    section_id: str
    chunk_id: str
    sub_chunk_index: int
    chunk_text: str
    score: float
    enriched_metadata: EnrichedMetadata | None = None


def query(
    text: str,
    store: VectorStore,
    embedder: Embedder,
    top_k: int = 10,
    mmr_lambda: float = DEFAULT_LAMBDA,
    metadata_by_section_id: dict[str, EnrichedMetadata] | None = None,
) -> list[RetrievalResult]:
    """Top-k retrieve API for the R3 dense RAG baseline.

    Args:
        text: Query string (natural-language regulatory question).
        store: Pre-built :class:`VectorStore` holding the corpus chunks.
        embedder: Same :class:`Embedder` the store was built with.
            Supplying a different embedder yields undefined results
            because the vector spaces may not align.
        top_k: Number of results to return after MMR reranking.
        mmr_lambda: MMR relevance/diversity tradeoff; see
            :func:`shiremoot_regulatory.retrieve.reranker.mmr_rerank`.
        metadata_by_section_id: Optional per-section
            :class:`EnrichedMetadata` map. When supplied, each
            :class:`RetrievalResult` carries the enrichment for its
            source section so the SMF reviewer audits provenance +
            jurisdiction + doctype in one object.

    Returns:
        List of :class:`RetrievalResult` of length ``min(top_k, store.size)``,
        sorted by MMR-selected order (first result = highest-relevance,
        subsequent results chosen for diversity).
    """
    if top_k <= 0:
        raise ValueError(f"top_k must be positive; got {top_k}")
    if store.size == 0:
        return []

    query_vectors = embedder.embed([text])
    if query_vectors.shape != (1, embedder.dim):
        raise ValueError(
            f"embedder returned shape {query_vectors.shape} for single query; "
            f"expected (1, {embedder.dim})"
        )
    query_vector = query_vectors[0]

    pool_size = max(_MIN_RERANK_POOL, top_k * _RERANK_POOL_MULTIPLIER)
    candidate_hits = store.search(query_vector, pool_size)
    if not candidate_hits:
        return []

    candidate_vectors = embedder.embed([h.chunk.text for h in candidate_hits])
    reranked = mmr_rerank(
        hits=candidate_hits,
        candidate_vectors=candidate_vectors,
        query_vector=query_vector,
        top_k=top_k,
        lambda_param=mmr_lambda,
    )

    return [_to_result(hit, metadata_by_section_id) for hit in reranked]


def _to_result(
    hit: SearchHit,
    metadata_by_section_id: dict[str, EnrichedMetadata] | None,
) -> RetrievalResult:
    meta: EnrichedMetadata | None = None
    if metadata_by_section_id is not None:
        meta = metadata_by_section_id.get(hit.chunk.section_id)
    return RetrievalResult(
        section_id=hit.chunk.section_id,
        chunk_id=hit.chunk.chunk_id,
        sub_chunk_index=hit.chunk.sub_chunk_index,
        chunk_text=hit.chunk.text,
        score=hit.score,
        enriched_metadata=meta,
    )
