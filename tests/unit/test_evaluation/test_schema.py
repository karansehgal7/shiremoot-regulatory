"""R4 schema + validator + JSON round-trip tests."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from shiremoot_regulatory.evaluation.benchmark import (
    BenchmarkValidationError,
    dump_pairs,
    load_pairs,
    pair_from_dict,
    pair_to_dict,
    validate_pairs,
)
from tests.unit.test_evaluation._helpers import pair, target


def test_valid_pair_passes() -> None:
    pair().validate()


def test_target_ids() -> None:
    assert target().target_id == "pra/ss1-23/v2023-05/P1.3"
    assert target(section=None).target_id == "pra/ss1-23/v2023-05"
    assert target().document_key == "pra/ss1-23"


@pytest.mark.parametrize(
    "bad",
    [
        {"source": "sec"},
        {"document": "not-a-slug"},
        {"version": "2023-05"},
        {"section": "-bad"},
        {"evidence": "  "},
    ],
)
def test_section_level_target_rejections(bad: dict[str, str]) -> None:
    with pytest.raises(BenchmarkValidationError):
        replace(target(), **bad).validate()


@pytest.mark.parametrize(
    "bad",
    [{"source": "sec"}, {"document": "not-a-slug"}, {"version": "v23"}],
)
def test_document_level_target_rejections(bad: dict[str, str]) -> None:
    with pytest.raises(BenchmarkValidationError):
        replace(target(section=None), **bad).validate()


@pytest.mark.parametrize(
    ("field_name", "value"),
    [
        ("tier", "SEVERE"),
        ("jurisdiction", "us-sec"),
        ("question_type", "trivia"),
        ("difficulty", "extreme"),
        ("verification_status", "guessed"),
        ("qa_id", " "),
        ("question", ""),
    ],
)
def test_pair_field_rejections(field_name: str, value: str) -> None:
    with pytest.raises(BenchmarkValidationError):
        replace(pair(), **{field_name: value}).validate()


def test_non_negative_needs_target() -> None:
    with pytest.raises(BenchmarkValidationError, match="needs a target"):
        pair(targets=()).validate()


def test_negative_must_have_no_targets() -> None:
    with pytest.raises(BenchmarkValidationError, match="no targets"):
        pair(question_type="negative").validate()
    pair(question_type="negative", targets=()).validate()


def test_collision_requires_forbidden_document() -> None:
    with pytest.raises(BenchmarkValidationError, match="forbidden"):
        pair(question_type="collision").validate()
    pair(question_type="collision", forbidden=("fca/fg22-5",)).validate()


def test_target_cannot_also_be_forbidden() -> None:
    with pytest.raises(BenchmarkValidationError, match="both target and forbidden"):
        pair(forbidden=("pra/ss1-23",)).validate()


def test_jurisdiction_must_match_targets() -> None:
    with pytest.raises(BenchmarkValidationError, match="inconsistent"):
        pair(jurisdiction="uk-fca").validate()


def test_multi_jurisdiction_for_cross_regulator_targets() -> None:
    eba = target(source="eba", document="irrbb-csrbb", version="v2022-10", section=None)
    with pytest.raises(BenchmarkValidationError, match="expected 'multi'"):
        pair(targets=(target(), eba)).validate()
    pair(targets=(target(), eba), jurisdiction="multi").validate()


def test_duplicate_ids_rejected() -> None:
    with pytest.raises(BenchmarkValidationError, match="duplicate"):
        validate_pairs([pair(), pair()])


def test_dict_round_trip() -> None:
    original = pair(question_type="collision", forbidden=("fca/fg22-5",))
    assert pair_from_dict(pair_to_dict(original)) == original


def test_dump_load_round_trip(tmp_path: Path) -> None:
    pairs = [pair("a"), pair("b", targets=(target(section=None),))]
    out = tmp_path / "bench.json"
    dump_pairs(pairs, out)
    assert load_pairs(out) == pairs


def test_dump_refuses_invalid(tmp_path: Path) -> None:
    with pytest.raises(BenchmarkValidationError):
        dump_pairs([pair(tier="NOPE")], tmp_path / "x.json")


def test_split_is_deterministic_stratified_and_disjoint() -> None:
    from shiremoot_regulatory.evaluation.benchmark import load_pairs as load_seed
    from shiremoot_regulatory.evaluation.benchmark import split_pairs

    seed = load_seed()
    first = split_pairs(seed)
    assert first == split_pairs(seed)
    ids = [p.qa_id for part in first.values() for p in part]
    assert sorted(ids) == sorted(p.qa_id for p in seed)
    assert len(set(ids)) == len(ids)
    test_tiers = {p.tier for p in first["test"]}
    assert {"CRITICAL", "MATERIAL"} <= test_tiers
    assert split_pairs(seed, salt="other") != first


def test_split_rejects_bad_ratios() -> None:
    from shiremoot_regulatory.evaluation.benchmark import split_pairs

    with pytest.raises(ValueError, match="ratios"):
        split_pairs([], ratios=(0.5, 0.5, 0.5))
