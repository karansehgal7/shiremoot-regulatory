"""Tests for R1 touch extended (29 December 2026) — 5-item scope.

Covers:
    1. FG22/5 (Consumer Duty) harvester target added
    2. SS1/23 v2026-04 (23 April 2026 revision) harvester target added
    3. SS2/21 (Outsourcing + Third-Party Risk) harvester target added
    4. ss2-19 slug renamed from the misdescribing 'ss2-19-pra-expectations-prop'
       to 'ss2-19-brexit-reporting-interpretation'
    5. (neg-001 flip + ss2-21 R4 pairs are covered by data/benchmark checks,
       not this module.)

The r4_seed_qa_pairs.json changes are schema-validated by the existing R4
test suite under tests/unit/test_evaluation/. SS2/21 parse-grammar
registration is covered by tests/unit/test_normalize/test_section_ids_ss221.py.
"""

from __future__ import annotations

from shiremoot_regulatory.corpora.r1_targets import TARGETS


def _by_slug(slug: str):
    """Return the ProbeTarget with this slug, or None."""
    for target in TARGETS:
        if target.slug == slug:
            return target
    return None


class TestR1TouchExtendedNewTargets:
    """The three new harvester targets are present with expected shape."""

    def test_fg22_5_consumer_duty_target_present(self) -> None:
        target = _by_slug("fg22-5-finalised-guidance")
        assert target is not None, (
            "FG22/5 (Consumer Duty) harvester target must be added in R1 touch extended "
            "to unblock Governance Registry theorem paper empirical layer."
        )
        assert target.source == "fca"
        assert target.expected_type == "pdf"
        assert "fca.org.uk" in target.url
        assert "fg22" in target.url.lower()

    def test_ss1_23_v2026_04_second_version_target_present(self) -> None:
        target = _by_slug("ss1-23-model-risk-v2026-04")
        assert target is not None, (
            "SS1/23 v2026-04 (23 April 2026 revision) harvester target must be added "
            "to supply temporal-validity training data alongside the v2023-05 text."
        )
        assert target.source == "pra"
        assert target.expected_type == "pdf"
        assert "bankofengland.co.uk" in target.url
        assert "2026" in target.url

    def test_ss2_21_outsourcing_target_present(self) -> None:
        target = _by_slug("ss2-21-outsourcing-tpr")
        assert target is not None, (
            "SS2/21 Outsourcing + Third-Party Risk harvester target must be added "
            "to cover SS2/21 Ch 4 materiality, Ch 5 register, Ch 8 audit rights, Ch 10 exit."
        )
        assert target.source == "pra"
        assert target.expected_type == "pdf"
        assert "bankofengland.co.uk" in target.url
        assert "ss221" in target.url.lower()


class TestR1TouchExtendedPreservedTargets:
    """The original 12 targets survive the touch (only slug rename + additions)."""

    def test_ss1_23_v2023_05_original_still_present(self) -> None:
        target = _by_slug("ss1-23-model-risk")
        assert target is not None, (
            "Original SS1/23 v2023-05 target must be preserved alongside the new v2026-04 entry "
            "so temporal-validity pairs (ss123-017, ss123-019) can distinguish the two versions."
        )
        assert target.source == "pra"
        assert "ss123.pdf" in target.url

    def test_fg23_5_still_present(self) -> None:
        # FG23/5 remuneration proportionality — distinct from FG22/5 Consumer Duty
        target = _by_slug("fg23-5-finalised-guidance")
        assert target is not None, "FG23/5 (SYSC 19D remuneration) must survive the touch."
        assert target.source == "fca"

    def test_prin_handbook_still_present(self) -> None:
        target = _by_slug("prin-handbook")
        assert target is not None, "PRIN handbook (includes PRIN 2A Consumer Duty) must survive."
        assert target.source == "fca"


class TestSS219SlugRename:
    """ss2-19 slug correctly renamed from misdescribing to descriptive."""

    def test_old_misdescribing_slug_removed(self) -> None:
        assert _by_slug("ss2-19-pra-expectations-prop") is None, (
            "Old misdescribing SS2/19 slug 'ss2-19-pra-expectations-prop' must be removed. "
            "SS2/19 is about interpreting reporting / disclosure requirements after Brexit, "
            "not PRA 'expectations' or 'proposals'."
        )

    def test_new_descriptive_slug_present(self) -> None:
        target = _by_slug("ss2-19-brexit-reporting-interpretation")
        assert target is not None, (
            "New descriptive SS2/19 slug 'ss2-19-brexit-reporting-interpretation' must be present. "
            "The URL is unchanged — only the harvester key is renamed."
        )
        assert target.source == "pra"
        assert "ss219.pdf" in target.url, "URL stays identical; only slug key renamed."


class TestR1TouchExtendedShapeInvariants:
    """Shape-level invariants after the touch."""

    def test_targets_count_after_r1_touch(self) -> None:
        # Original 12 + 3 new (FG22/5, SS1/23 v2026-04, SS2/21) = 15.
        assert len(TARGETS) == 15, (
            f"After R1 touch extended, TARGETS should have 15 entries "
            f"(12 original + 3 new); got {len(TARGETS)}."
        )

    def test_all_sources_valid(self) -> None:
        allowed_sources = {"pra", "fca", "eba", "boe"}
        for target in TARGETS:
            assert target.source in allowed_sources, (
                f"Invalid source {target.source!r} in target {target.slug!r}"
            )

    def test_all_expected_types_valid(self) -> None:
        allowed_types = {"pdf", "html"}
        for target in TARGETS:
            assert target.expected_type in allowed_types, (
                f"Invalid expected_type {target.expected_type!r} in target {target.slug!r}"
            )

    def test_slugs_are_unique(self) -> None:
        slugs = [t.slug for t in TARGETS]
        assert len(slugs) == len(set(slugs)), (
            f"Harvester slugs must be unique within TARGETS; "
            f"duplicates: {[s for s in slugs if slugs.count(s) > 1]}"
        )
