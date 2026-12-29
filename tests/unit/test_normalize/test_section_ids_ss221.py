"""Tests for R1 touch extended — SS2/21 slug registration in section_ids.

SS2/21 (Outsourcing + Third-Party Risk, 29 March 2021) is added to
KNOWN_DOCUMENT_SLUGS and to _GRAMMARS via the shared _generic_grammar
(same pattern as SS2/19 — no custom per-document grammar needed because
SS2/21 uses plain numeric chapter structure).

Covers:
    - "ss2-21" present in KNOWN_DOCUMENT_SLUGS frozenset (enables parse()
      to accept SectionId(document="ss2-21", ...) without ValueError).
    - ("pra", "ss2-21") registered in _GRAMMARS mapping to _generic_grammar
      (so parse() dispatches to the correct heading-grammar on R2 ingestion).
    - validate_schema() accepts canonical SS2/21 section ids with
      version pattern v<YYYY>-<MM> and hierarchical dot-notation sections.
    - validate_schema() still rejects malformed versions / empty sections
      (invariants from the locked schema stay intact for SS2/21 too).

FG22/5 (Consumer Duty) is NOT covered by this file because its slug and
collision signals were already registered in section_ids.py in PR #31
(Opus 5.5 R4 handback). The R1 touch extended only adds the harvester
target, not any section_ids changes for FG22/5.
"""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.section_ids import (
    KNOWN_DOCUMENT_SLUGS,
    SectionId,
    _GRAMMARS,
    validate_schema,
)


class TestSS221SlugRegistration:
    """SS2/21 slug is now known to parse() and validate_schema()."""

    def test_ss2_21_in_known_document_slugs(self) -> None:
        assert "ss2-21" in KNOWN_DOCUMENT_SLUGS, (
            "ss2-21 must be added to KNOWN_DOCUMENT_SLUGS in R1 touch extended "
            "so parse() accepts SectionId(document='ss2-21', ...) without raising."
        )

    def test_ss2_21_grammar_registered(self) -> None:
        assert ("pra", "ss2-21") in _GRAMMARS, (
            "('pra', 'ss2-21') must be registered in _GRAMMARS so parse() can "
            "dispatch SS2/21 markdown ingestion to the heading-grammar."
        )

    def test_fg22_5_slug_was_already_present(self) -> None:
        """Sanity: FG22/5 was already in KNOWN_DOCUMENT_SLUGS before R1 touch.

        The R1 touch extended adds only the harvester target for FG22/5, not
        the section_ids slug (which Opus 5.5 added in PR #31 for the R4
        collision-pair guardrails). This test anchors that assumption.
        """
        assert "fg22-5" in KNOWN_DOCUMENT_SLUGS


class TestSS221SectionIdValidation:
    """validate_schema() accepts canonical SS2/21 section ids."""

    def test_ss2_21_v2021_03_chapter_section(self) -> None:
        sid = SectionId(
            source="pra",
            document="ss2-21",
            version="v2021-03",
            section="4",
        )
        validate_schema(sid)
        assert str(sid) == "pra/ss2-21/v2021-03/4"

    def test_ss2_21_v2021_03_nested_paragraph(self) -> None:
        sid = SectionId(
            source="pra",
            document="ss2-21",
            version="v2021-03",
            section="4.2.1",
        )
        validate_schema(sid)
        assert str(sid) == "pra/ss2-21/v2021-03/4.2.1"

    def test_ss2_21_year_only_version_accepted(self) -> None:
        # VERSION_RE allows v<YYYY> as well as v<YYYY>-<MM> — pre-2020 archive
        # docs without a published month still work. SS2/21 has a month so
        # v2021-03 is correct; this test pins that year-only also parses.
        sid = SectionId(
            source="pra",
            document="ss2-21",
            version="v2021",
            section="5",
        )
        validate_schema(sid)


class TestSS221SectionIdRejection:
    """validate_schema() still rejects malformed SS2/21 section ids."""

    def test_rejects_version_without_v_prefix(self) -> None:
        sid = SectionId(
            source="pra",
            document="ss2-21",
            version="2021-03",  # missing 'v' prefix
            section="4.1",
        )
        with pytest.raises(ValueError, match="version"):
            validate_schema(sid)

    def test_rejects_empty_section(self) -> None:
        sid = SectionId(
            source="pra",
            document="ss2-21",
            version="v2021-03",
            section="",
        )
        with pytest.raises(ValueError, match="section"):
            validate_schema(sid)

    def test_rejects_section_starting_with_non_alnum(self) -> None:
        sid = SectionId(
            source="pra",
            document="ss2-21",
            version="v2021-03",
            section=".4.1",  # starts with '.'
        )
        with pytest.raises(ValueError, match="section"):
            validate_schema(sid)
