"""R3 MMR reranker tests."""

from __future__ import annotations

import numpy as np
import pytest

from shiremoot_regulatory.retrieve.chunking import RetrievalChunk
from shiremoot_regulatory.retrieve.reranker import DEFAULT_LAMBDA, mmr_rerank
from shiremoot_regulatory.retrieve.vector_store import SearchHit


def _make_hits_with_vectors(
    texts_and_scores: list[tuple[str, float]],
    vectors: np.ndarray,
) -> list[SearchHit]:
    return [
        SearchHit(
            chunk=RetrievalChunk(
                chunk_id=f"fca/fg23-5/v2023-12/A.{i}#0",
                section_id=f"fca/fg23-5/v2023-12/A.{i}",
                sub_chunk_index=0,
                text=text,
            ),
            score=score,
        )
        for i, (text, score) in enumerate(texts_and_scores)
    ]


def test_default_lambda_is_neutral_balance() -> None:
    assert DEFAULT_LAMBDA == 0.5


def test_mmr_returns_empty_list_for_empty_hits() -> None:
    assert (
        mmr_rerank(
            hits=[],
            candidate_vectors=np.zeros((0, 4), dtype=np.float32),
            query_vector=np.zeros(4, dtype=np.float32),
            top_k=5,
        )
        == []
    )


def test_mmr_rejects_invalid_lambda() -> None:
    with pytest.raises(ValueError, match="lambda_param must be"):
        mmr_rerank(
            hits=[],
            candidate_vectors=np.zeros((0, 4), dtype=np.float32),
            query_vector=np.zeros(4, dtype=np.float32),
            top_k=5,
            lambda_param=1.5,
        )


def test_mmr_rejects_non_positive_top_k() -> None:
    with pytest.raises(ValueError, match="top_k must be positive"):
        mmr_rerank(
            hits=[],
            candidate_vectors=np.zeros((0, 4), dtype=np.float32),
            query_vector=np.zeros(4, dtype=np.float32),
            top_k=0,
        )


def test_mmr_rejects_mismatched_vectors_and_hits() -> None:
    hits = _make_hits_with_vectors(
        [("a", 1.0)],
        vectors=np.zeros((1, 4), dtype=np.float32),
    )
    wrong_vectors = np.zeros((2, 4), dtype=np.float32)
    with pytest.raises(ValueError, match="candidate_vectors has 2 rows"):
        mmr_rerank(
            hits=hits,
            candidate_vectors=wrong_vectors,
            query_vector=np.zeros(4, dtype=np.float32),
            top_k=1,
        )


def test_mmr_lambda_one_matches_pure_relevance_order() -> None:
    """With lambda=1.0, MMR must return candidates ordered by raw query relevance.
    Candidates are 3-D unit vectors; query aligns with the first candidate."""
    query_vector = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    candidate_vectors = np.array(
        [
            [1.0, 0.0, 0.0],  # highest relevance
            [0.5, 0.5, 0.0],  # mid
            [0.0, 1.0, 0.0],  # low
        ],
        dtype=np.float32,
    )
    hits = _make_hits_with_vectors(
        [("alpha", 1.0), ("beta", 0.5), ("gamma", 0.0)],
        vectors=candidate_vectors,
    )
    reranked = mmr_rerank(
        hits=hits,
        candidate_vectors=candidate_vectors,
        query_vector=query_vector,
        top_k=3,
        lambda_param=1.0,
    )
    assert [h.chunk.chunk_id for h in reranked] == [
        "fca/fg23-5/v2023-12/A.0#0",
        "fca/fg23-5/v2023-12/A.1#0",
        "fca/fg23-5/v2023-12/A.2#0",
    ]


def test_mmr_lambda_zero_picks_diverse_candidates_after_first() -> None:
    """With lambda=0.0, MMR picks the first candidate by relevance (fixed by
    algorithm) then picks the MOST DIVERSE subsequent candidates."""
    query_vector = np.array([1.0, 0.0, 0.0], dtype=np.float32)
    candidate_vectors = np.array(
        [
            [1.0, 0.0, 0.0],  # most relevant (picked first)
            [0.99, 0.14, 0.0],  # near-duplicate of #0
            [0.0, 0.0, 1.0],  # most diverse from #0
        ],
        dtype=np.float32,
    )
    hits = _make_hits_with_vectors(
        [("alpha", 1.0), ("alpha-dup", 0.99), ("gamma", 0.0)],
        vectors=candidate_vectors,
    )
    reranked = mmr_rerank(
        hits=hits,
        candidate_vectors=candidate_vectors,
        query_vector=query_vector,
        top_k=2,
        lambda_param=0.0,
    )
    # First result is always the highest-relevance candidate; second under
    # lambda=0.0 should prefer diversity (gamma) over near-duplicate.
    assert reranked[0].chunk.chunk_id == "fca/fg23-5/v2023-12/A.0#0"
    assert reranked[1].chunk.chunk_id == "fca/fg23-5/v2023-12/A.2#0"


def test_mmr_caps_at_candidate_count() -> None:
    query_vector = np.array([1.0, 0.0], dtype=np.float32)
    candidate_vectors = np.array(
        [[1.0, 0.0], [0.0, 1.0]],
        dtype=np.float32,
    )
    hits = _make_hits_with_vectors(
        [("x", 1.0), ("y", 0.0)],
        vectors=candidate_vectors,
    )
    reranked = mmr_rerank(
        hits=hits,
        candidate_vectors=candidate_vectors,
        query_vector=query_vector,
        top_k=10,
    )
    assert len(reranked) == 2
