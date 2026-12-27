"""
tests.unit.test_normalize.test_section_ids
==========================================

R2.1 scaffold tests: schema-validator contract + the FG23/5 vs FG22/5 collision
refusal invariant. Parse-level tests are xfail here and get implemented in
R2.3 (PR #20) when the per-source heading grammars land.
"""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.section_ids import (
    ALLOWED_SOURCES,
    KNOWN_DOCUMENT_SLUGS,
    SectionId,
    VERSION_RE,
    parse,
    validate_schema,
)


# ---------------------------------------------------------------------------
# Schema validator — runnable from R2.1 onward
# ---------------------------------------------------------------------------

def test_allowed_sources_has_four_regulators() -> None:
    assert ALLOWED_SOURCES == frozenset({"pra", "fca", "eba", "boe"})


def test_known_document_slugs_distinguishes_fg23_5_and_fg22_5() -> None:
    """Lock the critical identity invariant at the slug-set level."""
    assert "fg23-5" in KNOWN_DOCUMENT_SLUGS
    assert "fg22-5" in KNOWN_DOCUMENT_SLUGS
    # They must be two different entries, not the same slug under aliases.
    assert "fg23-5" != "fg22-5"


@pytest.mark.parametrize(
    "version,ok",
    [
        ("v2023-12", True),
        ("v2023", True),
        ("v23-12", False),       # year must be 4-digit
        ("2023-12", False),      # must have "v" prefix
        ("v2023-1", False),      # month must be 2-digit
        ("v2023-12-05", False),  # day granularity not permitted in schema
    ],
)
def test_version_re_accepts_only_schema_compliant_strings(version: str, ok: bool) -> None:
    assert bool(VERSION_RE.match(version)) is ok


def test_validate_schema_accepts_canonical_fg23_5_section() -> None:
    sid = SectionId(source="fca", document="fg23-5", version="v2023-12", section="B.2.2")
    validate_schema(sid)  # should not raise
    assert str(sid) == "fca/fg23-5/v2023-12/B.2.2"


def test_validate_schema_accepts_canonical_ss1_23_section() -> None:
    sid = SectionId(source="pra", document="ss1-23", version="v2023-05", section="2.4")
    validate_schema(sid)
    assert str(sid) == "pra/ss1-23/v2023-05/2.4"


def test_validate_schema_rejects_unknown_source() -> None:
    sid = SectionId(source="sec", document="ss1-23", version="v2023-05", section="2.4")
    with pytest.raises(ValueError, match="section-id source"):
        validate_schema(sid)


def test_validate_schema_rejects_unregistered_document_slug() -> None:
    sid = SectionId(source="fca", document="fg99-99", version="v2099-01", section="A.1")
    with pytest.raises(ValueError, match="KNOWN_DOCUMENT_SLUGS"):
        validate_schema(sid)


def test_validate_schema_rejects_malformed_version() -> None:
    sid = SectionId(source="fca", document="fg23-5", version="2023-12", section="A.1")
    with pytest.raises(ValueError, match="v<YYYY>"):
        validate_schema(sid)


# ---------------------------------------------------------------------------
# Parse-level invariants — xfail until R2.3 lands
# ---------------------------------------------------------------------------

@pytest.mark.xfail(reason="parse() lands in R2.3 (PR #20)", strict=True)
def test_fg235_parts_abcd_extracted_from_sample_markdown() -> None:
    """Minimal smoke test for FG23/5 Part A/B/C/D section extraction.

    Once R2.3 lands, this fixture exercises the FCA FG-style grammar on a
    hand-crafted Markdown sample that mirrors FG23/5's structure.
    """
    md = (
        "# Part A: Introduction and interpretation\n\n"
        "## 1\n\nPreamble.\n\n"
        "# Part B: Proportionality levels\n\n"
        "## 2\n\n### 2.2\n\nLevel 2 criteria.\n\n"
        "# Part D: Guidance to firms\n\n"
        "## 3\n\nFinal guidance.\n"
    )
    doc = parse(md, source="fca", document="fg23-5", version="v2023-12")
    assert "A.1" in doc.sections
    assert "B.2.2" in doc.sections
    assert "D.3" in doc.sections


@pytest.mark.xfail(reason="parse() lands in R2.3 (PR #20)", strict=True)
def test_fg235_never_collides_with_fg225() -> None:
    """CRITICAL IDENTITY INVARIANT — R2.1 docstring guardrail.

    The FG23/5 (SYSC 19D remuneration) and FG22/5 (Consumer Duty) documents
    share the ``fca/<doc>/<ver>`` prefix shape but address entirely different
    domains. A corpus-ingestion bug that collapses the two into the same
    document slug would silently route remuneration-rule reward signal to
    Consumer Duty queries (and vice versa) and would not be caught by any
    scalar accuracy metric.

    The parser must raise ``ValueError`` when the ``document`` argument
    disagrees with evidence in the source text (e.g. body text referencing
    "Consumer Duty" while ``document="fg23-5"``). See
    docs/r2_normalize_design.md §Identity Guardrails for the full contract.
    """
    cd_markdown = (
        "# Part A: Introduction\n\n"
        "## 1\n\nThis finalised guidance explains the Consumer Duty "
        "(Principle 12) and PRIN 2A.\n"
    )
    with pytest.raises(ValueError, match="(?i)consumer duty|fg22-5"):
        parse(cd_markdown, source="fca", document="fg23-5", version="v2023-12")
