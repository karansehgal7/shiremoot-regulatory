"""Tests for shiremoot_regulatory.evaluation.corpus_verification."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shiremoot_regulatory.evaluation.benchmark import (
    BenchmarkQAPair,
    GroundTruthTarget,
    dump_pairs,
    load_pairs,
)
from shiremoot_regulatory.evaluation.corpus_verification import (
    PairVerification,
    TargetVerification,
    VerificationOutcome,
    VerificationReport,
    apply_verifications,
    candidate_section_paths,
    evidence_matches_section,
    format_summary,
    normalize_for_match,
    verify_benchmark_against_corpus,
    verify_pair,
    verify_pairs,
    verify_target,
)
from shiremoot_regulatory.normalize.section_ids import SectionedDocument

# ---------------------------------------------------------------------------
# normalize_for_match
# ---------------------------------------------------------------------------


class TestNormalizeForMatch:
    def test_collapses_whitespace_runs(self) -> None:
        assert normalize_for_match("firms  must   maintain") == "firms must maintain"

    def test_collapses_newlines_and_tabs(self) -> None:
        assert normalize_for_match("firms\nmust\tmaintain") == "firms must maintain"

    def test_case_folds(self) -> None:
        assert normalize_for_match("FIRMS Must Maintain") == "firms must maintain"

    def test_nfkc_expands_fi_ligature(self) -> None:
        # U+FB01 is the "fi" ligature.
        assert normalize_for_match("\ufb01rms") == "firms"

    def test_nfkc_expands_fl_ligature(self) -> None:
        # U+FB02 is the "fl" ligature.
        assert normalize_for_match("in\ufb02ation") == "inflation"

    def test_en_dash_becomes_hyphen(self) -> None:
        assert normalize_for_match("2022\u20132023") == "2022-2023"

    def test_em_dash_becomes_hyphen(self) -> None:
        assert normalize_for_match("firms\u2014must\u2014act") == "firms-must-act"

    def test_non_breaking_space_becomes_space(self) -> None:
        assert normalize_for_match("firms\u00a0must") == "firms must"

    def test_narrow_no_break_space_becomes_space(self) -> None:
        assert normalize_for_match("firms\u202fmust") == "firms must"

    def test_is_idempotent(self) -> None:
        raw = "FIRMS\u00a0must\u2013\n\n  maintain  a \ufb01rm"
        once = normalize_for_match(raw)
        twice = normalize_for_match(once)
        assert once == twice


# ---------------------------------------------------------------------------
# evidence_matches_section
# ---------------------------------------------------------------------------


class TestEvidenceMatchesSection:
    def test_exact_match(self) -> None:
        section = "Firms must maintain a model inventory."
        assert evidence_matches_section("must maintain a model inventory", section)

    def test_whitespace_collapsed_match(self) -> None:
        section = "Firms  must\n\nmaintain a model inventory."
        assert evidence_matches_section("must maintain a model inventory", section)

    def test_case_folded_match(self) -> None:
        section = "FIRMS MUST MAINTAIN A MODEL INVENTORY."
        assert evidence_matches_section("must maintain a model inventory", section)

    def test_ligature_match(self) -> None:
        # Section text has the "fi" ligature; evidence uses ASCII "fi".
        section = "\ufb01rms must maintain a model inventory"
        assert evidence_matches_section("firms must maintain", section)

    def test_dash_normalisation_match(self) -> None:
        # Section uses em-dash; evidence uses hyphen.
        section = "firms\u2014must\u2014act"
        assert evidence_matches_section("firms-must-act", section)

    def test_non_match_returns_false(self) -> None:
        section = "firms must maintain a model inventory"
        assert not evidence_matches_section("firms must liquidate", section)

    def test_empty_evidence_returns_false(self) -> None:
        assert not evidence_matches_section("", "any text")
        assert not evidence_matches_section("   ", "any text")


# ---------------------------------------------------------------------------
# candidate_section_paths
# ---------------------------------------------------------------------------


class TestCandidateSectionPaths:
    def test_none_target_returns_all_paths(self) -> None:
        paths = ["A.1", "A.2", "B.1"]
        assert candidate_section_paths(None, paths) == paths

    def test_exact_match_returns_only_that_path(self) -> None:
        paths = ["A", "A.1", "A.2", "B.1"]
        assert candidate_section_paths("A", paths) == ["A"]

    def test_descendant_match_when_no_exact(self) -> None:
        paths = ["A.1", "A.2", "A.2.1", "B.1"]
        # No exact "A" entry, so returns all descendants.
        assert candidate_section_paths("A", paths) == ["A.1", "A.2", "A.2.1"]

    def test_empty_when_no_descendants(self) -> None:
        paths = ["B.1", "B.2"]
        assert candidate_section_paths("A", paths) == []

    def test_sibling_paths_not_matched_as_descendants(self) -> None:
        # Target "A.1" should not match "A.10" (they are siblings, not parent/child).
        paths = ["A.1", "A.10"]
        assert candidate_section_paths("A.1", paths) == ["A.1"]
        # With "A.11" only, no exact "A.1" hit, descendants require "A.1." prefix.
        assert candidate_section_paths("A.1", ["A.10", "A.11"]) == []


# ---------------------------------------------------------------------------
# verify_target
# ---------------------------------------------------------------------------


def _make_doc(
    source: str, document: str, version: str, sections: dict[str, str]
) -> SectionedDocument:
    raw = "\n\n".join(sections.values())
    return SectionedDocument(
        source=source,
        document=document,
        version=version,
        sections=sections,
        raw_markdown=raw,
        sha256="0" * 64,  # placeholder, not checked in these tests
    )


class TestVerifyTarget:
    def test_match_exact_section(self) -> None:
        doc = _make_doc("pra", "ss1-23", "v2023-05", {"P1.2": "Firms must maintain inventory."})
        target = GroundTruthTarget(
            source="pra",
            document="ss1-23",
            version="v2023-05",
            section="P1.2",
            evidence="firms must maintain",
        )
        result = verify_target(target, {"pra/ss1-23/v2023-05": doc})
        assert result.outcome == VerificationOutcome.MATCH
        assert result.matched_section_path == "P1.2"

    def test_match_descendant_when_parent_absent(self) -> None:
        doc = _make_doc(
            "fca",
            "fg23-5",
            "v2023-12",
            {"B.1": "Level 1 firms...", "B.2.2": "Proportionality requires..."},
        )
        target = GroundTruthTarget(
            source="fca",
            document="fg23-5",
            version="v2023-12",
            section="B",
            evidence="proportionality requires",
        )
        result = verify_target(target, {"fca/fg23-5/v2023-12": doc})
        assert result.outcome == VerificationOutcome.MATCH
        assert result.matched_section_path == "B.2.2"

    def test_match_document_level_any_section(self) -> None:
        doc = _make_doc(
            "eba",
            "irrbb-csrbb",
            "v2022-10",
            {"GL1": "First guideline", "GL2": "Second guideline mentioning CSRBB"},
        )
        target = GroundTruthTarget(
            source="eba",
            document="irrbb-csrbb",
            version="v2022-10",
            section=None,
            evidence="mentioning csrbb",
        )
        result = verify_target(target, {"eba/irrbb-csrbb/v2022-10": doc})
        assert result.outcome == VerificationOutcome.MATCH
        assert result.matched_section_path == "GL2"

    def test_no_match_when_evidence_absent(self) -> None:
        doc = _make_doc("pra", "ss1-23", "v2023-05", {"P1.2": "Something else entirely."})
        target = GroundTruthTarget(
            source="pra",
            document="ss1-23",
            version="v2023-05",
            section="P1.2",
            evidence="firms must liquidate",
        )
        result = verify_target(target, {"pra/ss1-23/v2023-05": doc})
        assert result.outcome == VerificationOutcome.NO_MATCH
        assert result.matched_section_path is None

    def test_section_missing_when_no_candidate_paths(self) -> None:
        doc = _make_doc("pra", "ss1-23", "v2023-05", {"P1.2": "text"})
        target = GroundTruthTarget(
            source="pra",
            document="ss1-23",
            version="v2023-05",
            section="P9.9",
            evidence="anything",
        )
        result = verify_target(target, {"pra/ss1-23/v2023-05": doc})
        assert result.outcome == VerificationOutcome.SECTION_MISSING

    def test_document_missing_when_not_in_corpus(self) -> None:
        target = GroundTruthTarget(
            source="pra",
            document="ss1-23",
            version="v2023-05",
            section="P1.2",
            evidence="anything",
        )
        result = verify_target(target, {})
        assert result.outcome == VerificationOutcome.DOCUMENT_MISSING


# ---------------------------------------------------------------------------
# verify_pair / verify_pairs
# ---------------------------------------------------------------------------


_DEFAULT_TARGET = GroundTruthTarget(
    source="pra",
    document="ss1-23",
    version="v2023-05",
    section="P1.2",
    evidence="firms must maintain",
)


def _pair(
    *,
    qa_id: str = "ss123-001",
    question: str = "What does SS1/23 require?",
    answer: str = "A model inventory.",
    tier: str = "CRITICAL",
    jurisdiction: str = "uk-pra",
    question_type: str = "factual",
    difficulty: str = "medium",
    targets: tuple[GroundTruthTarget, ...] = (_DEFAULT_TARGET,),
    verification_status: str = "source-anchored",
    forbidden_documents: tuple[str, ...] = (),
) -> BenchmarkQAPair:
    # Negative pairs must have no targets per the benchmark schema; honour that
    # by auto-clearing targets when the helper is used for a negative pair.
    if question_type == "negative":
        targets = ()
    return BenchmarkQAPair(
        qa_id=qa_id,
        question=question,
        answer=answer,
        tier=tier,
        jurisdiction=jurisdiction,
        question_type=question_type,
        difficulty=difficulty,
        targets=targets,
        forbidden_documents=forbidden_documents,
        verification_status=verification_status,
    )


class TestVerifyPair:
    def test_all_targets_match_is_fully_verified(self) -> None:
        doc = _make_doc("pra", "ss1-23", "v2023-05", {"P1.2": "Firms must maintain inventory."})
        pair = _pair(
            targets=(
                GroundTruthTarget(
                    source="pra",
                    document="ss1-23",
                    version="v2023-05",
                    section="P1.2",
                    evidence="firms must maintain",
                ),
            )
        )
        result = verify_pair(pair, {"pra/ss1-23/v2023-05": doc})
        assert result.is_fully_verified

    def test_any_target_failing_breaks_full_verification(self) -> None:
        doc = _make_doc("pra", "ss1-23", "v2023-05", {"P1.2": "Firms must maintain inventory."})
        pair = _pair(
            targets=(
                GroundTruthTarget(
                    source="pra",
                    document="ss1-23",
                    version="v2023-05",
                    section="P1.2",
                    evidence="firms must maintain",
                ),
                GroundTruthTarget(
                    source="pra",
                    document="ss1-23",
                    version="v2023-05",
                    section="P1.2",
                    evidence="completely absent phrase",
                ),
            )
        )
        result = verify_pair(pair, {"pra/ss1-23/v2023-05": doc})
        assert not result.is_fully_verified

    def test_negative_pair_is_never_fully_verified(self) -> None:
        pair = _pair(
            qa_id="neg-001",
            question_type="negative",
            targets=(),
        )
        result = verify_pair(pair, {})
        assert result.is_negative
        assert not result.is_fully_verified


# ---------------------------------------------------------------------------
# apply_verifications
# ---------------------------------------------------------------------------


class TestApplyVerifications:
    def test_promotes_source_anchored_to_corpus_verified(self) -> None:
        pair = _pair(verification_status="source-anchored")
        report = VerificationReport(
            pair_results=(
                PairVerification(
                    qa_id=pair.qa_id,
                    target_results=(
                        TargetVerification(
                            target=GroundTruthTarget(
                                source="pra",
                                document="ss1-23",
                                version="v2023-05",
                                section="P1.2",
                                evidence="x",
                            ),
                            outcome=VerificationOutcome.MATCH,
                            matched_section_path="P1.2",
                        ),
                    ),
                    is_negative=False,
                ),
            )
        )
        updated = apply_verifications([pair], report)
        assert updated[0].verification_status == "corpus-verified"

    def test_does_not_demote_already_corpus_verified(self) -> None:
        pair = _pair(verification_status="corpus-verified")
        # Report says this pair FAILED but it's already corpus-verified — we never demote.
        report = VerificationReport(
            pair_results=(
                PairVerification(
                    qa_id=pair.qa_id,
                    target_results=(
                        TargetVerification(
                            target=GroundTruthTarget(
                                source="pra",
                                document="ss1-23",
                                version="v2023-05",
                                section="P1.2",
                                evidence="x",
                            ),
                            outcome=VerificationOutcome.NO_MATCH,
                            matched_section_path=None,
                        ),
                    ),
                    is_negative=False,
                ),
            )
        )
        updated = apply_verifications([pair], report)
        assert updated[0].verification_status == "corpus-verified"

    def test_leaves_failed_source_anchored_alone(self) -> None:
        pair = _pair(verification_status="source-anchored")
        report = VerificationReport(
            pair_results=(
                PairVerification(
                    qa_id=pair.qa_id,
                    target_results=(
                        TargetVerification(
                            target=GroundTruthTarget(
                                source="pra",
                                document="ss1-23",
                                version="v2023-05",
                                section="P1.2",
                                evidence="x",
                            ),
                            outcome=VerificationOutcome.NO_MATCH,
                            matched_section_path=None,
                        ),
                    ),
                    is_negative=False,
                ),
            )
        )
        updated = apply_verifications([pair], report)
        assert updated[0].verification_status == "source-anchored"


# ---------------------------------------------------------------------------
# verify_benchmark_against_corpus (end-to-end disk entry point)
# ---------------------------------------------------------------------------


class TestVerifyBenchmarkAgainstCorpus:
    def test_full_cycle_rewrites_file_with_promoted_statuses(self, tmp_path: Path) -> None:
        pair_pass = _pair(
            qa_id="pass-001",
            targets=(
                GroundTruthTarget(
                    source="pra",
                    document="ss1-23",
                    version="v2023-05",
                    section="P1.2",
                    evidence="firms must maintain",
                ),
            ),
        )
        pair_fail = _pair(
            qa_id="fail-001",
            targets=(
                GroundTruthTarget(
                    source="pra",
                    document="ss1-23",
                    version="v2023-05",
                    section="P1.2",
                    evidence="totally absent phrase",
                ),
            ),
        )
        benchmark_in = tmp_path / "pairs_in.json"
        dump_pairs([pair_pass, pair_fail], benchmark_in)

        doc = _make_doc("pra", "ss1-23", "v2023-05", {"P1.2": "Firms must maintain inventory."})
        benchmark_out = tmp_path / "pairs_out.json"
        report = verify_benchmark_against_corpus(
            benchmark_path=benchmark_in,
            sectioned_documents={"pra/ss1-23/v2023-05": doc},
            write_path=benchmark_out,
        )

        assert report.verified_count == 1
        assert report.failed_count == 1
        reloaded = load_pairs(benchmark_out)
        status_by_id = {p.qa_id: p.verification_status for p in reloaded}
        assert status_by_id["pass-001"] == "corpus-verified"
        assert status_by_id["fail-001"] == "source-anchored"

    def test_dry_run_leaves_file_untouched(self, tmp_path: Path) -> None:
        pair_pass = _pair(
            targets=(
                GroundTruthTarget(
                    source="pra",
                    document="ss1-23",
                    version="v2023-05",
                    section="P1.2",
                    evidence="firms must maintain",
                ),
            ),
        )
        benchmark = tmp_path / "pairs.json"
        dump_pairs([pair_pass], benchmark)
        before_bytes = benchmark.read_bytes()
        doc = _make_doc("pra", "ss1-23", "v2023-05", {"P1.2": "Firms must maintain inventory."})

        report = verify_benchmark_against_corpus(
            benchmark_path=benchmark,
            sectioned_documents={"pra/ss1-23/v2023-05": doc},
            write_path=None,
        )

        assert report.verified_count == 1
        assert benchmark.read_bytes() == before_bytes


# ---------------------------------------------------------------------------
# format_summary
# ---------------------------------------------------------------------------


class TestFormatSummary:
    def test_lists_failed_targets(self) -> None:
        report = VerificationReport(
            pair_results=(
                PairVerification(
                    qa_id="fail-001",
                    target_results=(
                        TargetVerification(
                            target=GroundTruthTarget(
                                source="pra",
                                document="ss1-23",
                                version="v2023-05",
                                section="P1.2",
                                evidence="x",
                            ),
                            outcome=VerificationOutcome.NO_MATCH,
                            matched_section_path=None,
                        ),
                    ),
                    is_negative=False,
                ),
            )
        )
        summary = format_summary(report)
        assert "Total pairs:          1" in summary
        assert "Failed targets:" in summary
        assert "fail-001" in summary
        assert "no_match" in summary

    def test_hides_fail_section_when_all_pass(self) -> None:
        report = VerificationReport(pair_results=())
        summary = format_summary(report)
        assert "Failed targets:" not in summary


# ---------------------------------------------------------------------------
# Live-seed-set invariant: corpus_verification APIs do not crash on the
# shipped 54-pair R4 seed set, even against an empty corpus. This guards the
# apply_verifications + load_pairs round-trip against future seed-set changes.
# ---------------------------------------------------------------------------


def test_seed_set_round_trip_against_empty_corpus(tmp_path: Path) -> None:
    pairs = load_pairs()
    report = verify_pairs(pairs, {})
    updated = apply_verifications(pairs, report)
    # Nothing promoted (empty corpus), nothing demoted, count preserved.
    assert len(updated) == len(pairs)
    assert all(
        new.verification_status == old.verification_status
        for new, old in zip(updated, pairs, strict=True)
    )
    # And the round-trip dump + reload preserves the data exactly.
    out = tmp_path / "round_trip.json"
    dump_pairs(updated, out)
    reloaded = load_pairs(out)
    assert len(reloaded) == len(pairs)


# ---------------------------------------------------------------------------
# JSON write smoke test — the written file is parseable and matches the
# schema the loader expects (prevents accidental serialisation drift).
# ---------------------------------------------------------------------------


def test_write_path_produces_schema_version_r4_1(tmp_path: Path) -> None:
    pair = _pair()
    benchmark_in = tmp_path / "in.json"
    dump_pairs([pair], benchmark_in)
    benchmark_out = tmp_path / "out.json"
    verify_benchmark_against_corpus(
        benchmark_path=benchmark_in,
        sectioned_documents={},
        write_path=benchmark_out,
    )
    with benchmark_out.open() as handle:
        payload = json.load(handle)
    assert payload["schema_version"] == "r4.1"
    assert len(payload["pairs"]) == 1


# ---------------------------------------------------------------------------
# Edge case: verify_pairs on an empty pair list returns an empty report.
# ---------------------------------------------------------------------------


def test_verify_pairs_empty_input() -> None:
    report = verify_pairs([], {})
    assert report.verified_count == 0
    assert report.failed_count == 0
    assert report.negative_count == 0
    assert report.pair_results == ()


# ---------------------------------------------------------------------------
# Parametrised sanity: the match tolerance works through several realistic
# PDF-normalisation variants rolled into one.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("section_text", "evidence"),
    [
        # Em-dash in source text, hyphen in evidence (hyphenated compound).
        ("Firms  must\u2014maintain  a  model\u00a0inventory.", "firms must-maintain a model"),
        # Ligature "fi" in source; ASCII "fi" in evidence.
        ("The \ufb01rm must act proportionately.", "the firm must act"),
        # Compound term hyphenated the same way in both (common regulator style).
        ("Material\u2013risk\u2013taker threshold applies.", "material-risk-taker"),
        # Multi-line wrapped phrase (common PDF→MD artefact).
        ("Second Line\nof Defence\nis AML", "second line of defence is aml"),
        # Non-breaking space between words.
        ("The\u00a0firm\u00a0must\u00a0maintain", "the firm must maintain"),
    ],
)
def test_realistic_normalisation_variants(section_text: str, evidence: str) -> None:
    assert evidence_matches_section(evidence, section_text)
