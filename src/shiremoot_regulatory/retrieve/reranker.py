"""
reranker.py
===========

R3 scope: Maximal Marginal Relevance (MMR) reranker.

MMR trades off relevance against diversity. For a candidate set of
hits returned by the vector store, MMR picks :math:`k` results that
collectively maximise relevance to the query AND minimise redundancy
among themselves. The tradeoff is controlled by ``lambda_param``:

    score_mmr(c) = lambda * sim(q, c) - (1 - lambda) * max(sim(c, s))

where ``s`` ranges over already-selected results.

``lambda_param = 1.0`` reduces MMR to pure relevance (standard top-k).
``lambda_param = 0.0`` picks the most diverse set regardless of query
relevance. R4's benchmark sweeps ``lambda_param`` to pin the production
default; R3 ships 0.5 as a neutral baseline.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import numpy as np

from shiremoot_regulatory.retrieve.vector_store import SearchHit

if TYPE_CHECKING:
    from numpy.typing import NDArray

#: Default MMR tradeoff parameter — neutral relevance/diversity split.
DEFAULT_LAMBDA: Final[float] = 0.5


def mmr_rerank(
    hits: list[SearchHit],
    candidate_vectors: NDArray[np.float32],
    query_vector: NDArray[np.float32],
    top_k: int,
    lambda_param: float = DEFAULT_LAMBDA,
) -> list[SearchHit]:
    """Rerank ``hits`` using MMR to balance relevance and diversity.

    Args:
        hits: Candidate hits from the vector store, in descending score
            order. ``len(hits)`` must equal ``candidate_vectors.shape[0]``.
        candidate_vectors: L2-normalised embedding matrix with shape
            ``(len(hits), embedding_dim)``. Row ``i`` corresponds to
            ``hits[i]``.
        query_vector: L2-normalised query embedding with shape
            ``(embedding_dim,)``.
        top_k: Number of results to select. If larger than ``len(hits)``,
            all candidates are returned.
        lambda_param: Relevance-vs-diversity tradeoff in ``[0.0, 1.0]``.

    Returns:
        Reranked ``SearchHit`` list of length ``min(top_k, len(hits))``.
    """
    if not 0.0 <= lambda_param <= 1.0:
        raise ValueError(f"lambda_param must be in [0, 1]; got {lambda_param}")
    if top_k <= 0:
        raise ValueError(f"top_k must be positive; got {top_k}")
    if not hits:
        return []
    if candidate_vectors.shape[0] != len(hits):
        raise ValueError(
            f"candidate_vectors has {candidate_vectors.shape[0]} rows; "
            f"expected {len(hits)} to match hits"
        )

    effective_top_k = min(top_k, len(hits))

    # Precompute query-relevance scores (dot-products with L2-normalised
    # vectors = cosine similarity).
    relevance = candidate_vectors @ query_vector

    selected_indices: list[int] = []
    remaining_indices = list(range(len(hits)))

    # First pick: highest relevance.
    first_idx = int(np.argmax(relevance))
    selected_indices.append(first_idx)
    remaining_indices.remove(first_idx)

    while len(selected_indices) < effective_top_k and remaining_indices:
        selected_matrix = candidate_vectors[selected_indices]
        # For each remaining candidate, max similarity to any selected.
        remaining_matrix = candidate_vectors[remaining_indices]
        pairwise = remaining_matrix @ selected_matrix.T
        max_similarity = pairwise.max(axis=1)

        mmr_scores = (
            lambda_param * relevance[remaining_indices] - (1.0 - lambda_param) * max_similarity
        )
        best_local = int(np.argmax(mmr_scores))
        best_global = remaining_indices[best_local]
        selected_indices.append(best_global)
        remaining_indices.remove(best_global)

    return [hits[i] for i in selected_indices]
