"""R4 LLM-expansion protocol tests (prompting, parsing, review gate)."""

from __future__ import annotations

import pytest

from shiremoot_regulatory.evaluation.expansion import (
    OPERATORS,
    audit_sample,
    batch_needs_escalation,
    build_expansion_prompt,
    make_candidate,
    parse_generation,
    requires_full_review,
)
from tests.unit.test_evaluation._helpers import pair

CORPUS = ["pra/ss1-23", "fca/fg23-5"]


@pytest.mark.parametrize("operator", [op for op in OPERATORS if op != "collision"])
def test_prompt_is_deterministic(operator: str) -> None:
    seed = pair()
    assert build_expansion_prompt(seed, operator, CORPUS) == build_expansion_prompt(
        seed, operator, CORPUS
    )
    assert f"OPERATOR: {operator}" in build_expansion_prompt(seed, operator, CORPUS)


def test_prompt_errors() -> None:
    with pytest.raises(ValueError, match="unknown operator"):
        build_expansion_prompt(pair(), "summarise", CORPUS)
    with pytest.raises(ValueError, match="distractor"):
        build_expansion_prompt(pair(), "collision", CORPUS)


def test_parse_generation() -> None:
    assert parse_generation("QUESTION: Why?\nNOTE: because") == ("Why?", "because")
    with pytest.raises(ValueError, match="QUESTION"):
        parse_generation("NOTE: only")


def test_paraphrase_inherits_targets() -> None:
    seed = pair()
    cand = make_candidate(seed, "paraphrase", "Reworded?", "", 1)
    assert cand.targets == seed.targets
    assert cand.verification_status == "llm-candidate"
    assert cand.qa_id == "t-001-xpar01"
    cand.validate()


def test_hard_negative_drops_targets() -> None:
    cand = make_candidate(pair(), "hard-negative", "Out of corpus?", "lives in SS3/18", 2)
    assert cand.is_negative
    assert cand.targets == ()
    cand.validate()


def test_collision_adds_forbidden_document() -> None:
    cand = make_candidate(pair(), "collision", "Tricky?", "", 3, distractor="fca/fg22-5")
    assert cand.question_type == "collision"
    assert "fca/fg22-5" in cand.forbidden_documents
    cand.validate()


def test_temporal_operator_sets_type() -> None:
    assert make_candidate(pair(), "temporal", "Still in force?", "", 4).question_type == (
        "temporal-validity"
    )


def test_review_gate() -> None:
    assert requires_full_review(pair(tier="CRITICAL"))
    assert requires_full_review(pair(tier="MODERATE", question_type="negative", targets=()))
    assert not requires_full_review(pair(tier="MODERATE"))


def test_audit_sample_is_seeded_and_skips_mandatory() -> None:
    pool = [pair(f"m{i}", tier="MODERATE") for i in range(10)] + [pair("c", tier="CRITICAL")]
    first = audit_sample(pool)
    assert first == audit_sample(pool)
    assert len(first) == 2
    assert all(p.tier != "CRITICAL" for p in first)
    assert audit_sample([pair("c", tier="CRITICAL")]) == []
    with pytest.raises(ValueError, match="rate"):
        audit_sample(pool, rate=0.0)


def test_escalation_threshold() -> None:
    assert not batch_needs_escalation(10, 1)
    assert batch_needs_escalation(10, 2)
    assert not batch_needs_escalation(0, 0)
