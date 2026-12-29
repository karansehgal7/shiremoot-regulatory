"""Invariants the shipped R4 seed set must keep (coverage, guardrails, H-R6 power)."""

from __future__ import annotations

from collections import Counter

import pytest

from shiremoot_regulatory.evaluation.benchmark import DEFAULT_SEED_PATH, BenchmarkQAPair, load_pairs


@pytest.fixture(scope="module")
def seed() -> list[BenchmarkQAPair]:
    return load_pairs()


def test_default_path_exists() -> None:
    assert DEFAULT_SEED_PATH.is_file()


def test_expected_seed_size(seed: list[BenchmarkQAPair]) -> None:
    assert len(seed) == 54


def test_all_four_tiers_present_and_h_r6_powered(seed: list[BenchmarkQAPair]) -> None:
    tiers = Counter(p.tier for p in seed)
    assert set(tiers) == {"CRITICAL", "MATERIAL", "MODERATE", "IMMATERIAL"}
    assert tiers["CRITICAL"] + tiers["MATERIAL"] >= 30


def test_every_regulator_covered(seed: list[BenchmarkQAPair]) -> None:
    sources = {t.source for p in seed for t in p.targets}
    assert sources == {"pra", "fca", "eba", "boe"}


def test_fg23_5_fg22_5_collision_guardrail(seed: list[BenchmarkQAPair]) -> None:
    collisions = [p for p in seed if p.question_type == "collision"]
    assert len(collisions) >= 3
    guarded = [
        p
        for p in collisions
        if "fca/fg22-5" in p.forbidden_documents or "fca/fg23-5" in p.forbidden_documents
    ]
    assert len(guarded) == len(collisions)


def test_ss1_23_intra_document_collision_probe(seed: list[BenchmarkQAPair]) -> None:
    sections = {t.section for p in seed for t in p.targets if t.document == "ss1-23"}
    assert {"1.2", "P1.2"} <= sections


def test_negatives_present(seed: list[BenchmarkQAPair]) -> None:
    negatives = [p for p in seed if p.is_negative]
    assert len(negatives) >= 3
    assert all(not p.targets for p in negatives)


def test_temporal_validity_pairs_cover_withdrawn_fg23_5(seed: list[BenchmarkQAPair]) -> None:
    temporal = [p for p in seed if p.question_type == "temporal-validity"]
    assert any(t.document == "fg23-5" for p in temporal for t in p.targets)


def test_positive_pairs_cite_a_source_url(seed: list[BenchmarkQAPair]) -> None:
    assert all(p.source_url.startswith("https://") for p in seed if not p.is_negative)


def test_seed_is_hand_authored(seed: list[BenchmarkQAPair]) -> None:
    assert {p.verification_status for p in seed} == {"source-anchored"}
