"""R4 hierarchical retrieval metric tests."""

from __future__ import annotations

import math

import pytest

from shiremoot_regulatory.evaluation.metrics import (
    ANCESTOR_GAIN,
    PairScore,
    aggregate,
    relevance_gain,
    score_pair,
    to_section_ids,
)
from tests.unit.test_evaluation._helpers import pair, target

SS = "pra/ss1-23/v2023-05"


@pytest.mark.parametrize(
    ("retrieved", "expected"),
    [
        (f"{SS}/P1.3", 1.0),  # exact
        (f"{SS}/P1.3.c", 1.0),  # descendant
        (f"{SS}/P1", ANCESTOR_GAIN),  # ancestor
        (f"{SS}/P1.2", 0.0),  # sibling
        (f"{SS}/P1.30", 0.0),  # prefix but not a path descendant
        (f"{SS}/1.3", 0.0),  # intro paragraph, not the principle
        ("pra/ss1-23/v2026-04/P1.3", 0.0),  # wrong version
        ("pra/ss2-19/v2019-04/P1.3", 0.0),  # wrong document
        ("garbage", 0.0),
    ],
)
def test_relevance_gain(retrieved: str, expected: float) -> None:
    assert relevance_gain(retrieved, target()) == expected


def test_document_level_target_matches_any_section() -> None:
    doc_target = target(section=None)
    assert relevance_gain(f"{SS}/P4.5", doc_target) == 1.0
    assert relevance_gain("pra/ss1-23/v2019-01/P4.5", doc_target) == 0.0


def test_intra_document_collision_scores_zero() -> None:
    """Intro 1.2 (scope) must not satisfy a Principle 1.2 (inventory) target."""
    assert relevance_gain(f"{SS}/1.2", target(section="P1.2")) == 0.0


def test_to_section_ids_strips_chunks_and_dedups() -> None:
    assert to_section_ids([f"{SS}/P1.3#0", f"{SS}/P1.3#1", f"{SS}/P2.2#0", f"{SS}/P1.3"]) == [
        f"{SS}/P1.3",
        f"{SS}/P2.2",
    ]


def test_perfect_retrieval() -> None:
    score = score_pair(pair(), [f"{SS}/P1.3#0", f"{SS}/P2.2#0"])
    assert score.ndcg == 1.0
    assert score.recall == 1.0
    assert score.reciprocal_rank == 1.0
    assert score.forbidden_rate is None


def test_rank_two_hit() -> None:
    score = score_pair(pair(), [f"{SS}/P2.2", f"{SS}/P1.3"])
    assert score.reciprocal_rank == 0.5
    assert score.ndcg == pytest.approx(1 / math.log2(3))


def test_ancestor_only_gives_partial_credit_and_no_rr() -> None:
    score = score_pair(pair(), [f"{SS}/P1"])
    assert score.recall == ANCESTOR_GAIN
    assert score.ndcg == ANCESTOR_GAIN
    assert score.reciprocal_rank == 0.0


def test_consume_once_bounds_ndcg_for_document_targets() -> None:
    """Many sections of one document-level target earn gain only once."""
    retrieved = [f"{SS}/P{i}.1" for i in range(1, 6)]
    score = score_pair(pair(targets=(target(section=None),)), retrieved)
    assert score.ndcg == 1.0
    assert score.recall == 1.0


def test_two_targets_partial_recall() -> None:
    two = pair(targets=(target(section="P1.3"), target(section="P4.5")))
    score = score_pair(two, [f"{SS}/P1.3", f"{SS}/P3.1"])
    assert score.recall == 0.5
    assert 0.0 < score.ndcg < 1.0


def test_cutoff_applies_after_chunk_dedup() -> None:
    retrieved = [f"{SS}/P2.2#0", f"{SS}/P2.2#1", f"{SS}/P1.3#0"]
    assert score_pair(pair(), retrieved, k=2).recall == 1.0
    assert score_pair(pair(), retrieved, k=1).recall == 0.0


def test_forbidden_rate_flags_collisions() -> None:
    collision = pair(
        targets=(target(source="fca", document="fg23-5", version="v2023-12", section="B"),),
        jurisdiction="uk-fca",
        question_type="collision",
        forbidden=("fca/fg22-5",),
    )
    score = score_pair(collision, ["fca/fg22-5/v2022-07/4.13", "fca/fg23-5/v2023-12/B.2.2"])
    assert score.forbidden_rate == 0.5
    assert score.reciprocal_rank == 0.5


def test_empty_retrieval() -> None:
    score = score_pair(pair(), [])
    assert (score.ndcg, score.recall, score.reciprocal_rank) == (0.0, 0.0, 0.0)


def test_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="k must be positive"):
        score_pair(pair(), [], k=0)
    with pytest.raises(ValueError, match="negative"):
        score_pair(pair(question_type="negative", targets=()), [])


def test_aggregate() -> None:
    scores = [
        PairScore("a", 1.0, 1.0, 1.0, None),
        PairScore("b", 0.0, 0.0, 0.0, 0.5),
    ]
    agg = aggregate(scores)
    assert (agg.n_pairs, agg.ndcg, agg.recall, agg.mrr) == (2, 0.5, 0.5, 0.5)
    assert agg.forbidden_rate == 0.5
    assert aggregate([]).n_pairs == 0
