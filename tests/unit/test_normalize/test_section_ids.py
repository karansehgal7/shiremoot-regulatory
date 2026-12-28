"""
tests.unit.test_normalize.test_section_ids
==========================================

R2.1 scaffold + R2.6 parse() coverage:

* schema-validator contract (R2.1)
* FG23/5 Parts A–E extraction + the FG23/5 ↔ FG22/5 identity collision refusal
  (R2.6 — flips the two R2.1 xfails to passing)
* per-source grammar coverage (R2.6): FG23/5, FG22/5, PRIN, SS1/23
  P-prefix zone switching, BoE MPR MPS handling, EBA/BoE generic fallback
* schema violations raised by parse() when a grammar emits a bad section id
"""

from __future__ import annotations

import hashlib

import pytest

from shiremoot_regulatory.normalize.section_ids import (
    ALLOWED_SOURCES,
    KNOWN_DOCUMENT_SLUGS,
    VERSION_RE,
    SectionedDocument,
    SectionId,
    parse,
    validate_schema,
)

# ---------------------------------------------------------------------------
# Schema validator — R2.1 scaffold, still green at R2.6
# ---------------------------------------------------------------------------


def test_allowed_sources_has_four_regulators() -> None:
    assert frozenset({"pra", "fca", "eba", "boe"}) == ALLOWED_SOURCES


def test_known_document_slugs_distinguishes_fg23_5_and_fg22_5() -> None:
    """Lock the critical identity invariant at the slug-set level."""
    assert "fg23-5" in KNOWN_DOCUMENT_SLUGS
    assert "fg22-5" in KNOWN_DOCUMENT_SLUGS
    assert "fg23-5" != "fg22-5"


@pytest.mark.parametrize(
    "version,ok",
    [
        ("v2023-12", True),
        ("v2023", True),
        ("v23-12", False),
        ("2023-12", False),
        ("v2023-1", False),
        ("v2023-12-05", False),
    ],
)
def test_version_re_accepts_only_schema_compliant_strings(version: str, ok: bool) -> None:
    assert bool(VERSION_RE.match(version)) is ok


def test_validate_schema_accepts_canonical_fg23_5_section() -> None:
    sid = SectionId(source="fca", document="fg23-5", version="v2023-12", section="B.2.2")
    validate_schema(sid)
    assert str(sid) == "fca/fg23-5/v2023-12/B.2.2"


def test_validate_schema_accepts_canonical_ss1_23_section() -> None:
    sid = SectionId(source="pra", document="ss1-23", version="v2023-05", section="2.4")
    validate_schema(sid)
    assert str(sid) == "pra/ss1-23/v2023-05/2.4"


def test_validate_schema_accepts_ss1_23_principle_with_p_prefix() -> None:
    sid = SectionId(source="pra", document="ss1-23", version="v2023-05", section="P1.2")
    validate_schema(sid)
    assert str(sid) == "pra/ss1-23/v2023-05/P1.2"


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
# parse() input validation — R2.6
# ---------------------------------------------------------------------------


def test_parse_rejects_unknown_source() -> None:
    with pytest.raises(ValueError, match="source"):
        parse("# 1\n", source="sec", document="ss1-23", version="v2023-05")


def test_parse_rejects_unknown_document_slug() -> None:
    with pytest.raises(ValueError, match="KNOWN_DOCUMENT_SLUGS"):
        parse("# 1\n", source="fca", document="fg99-99", version="v2023-12")


def test_parse_rejects_malformed_version() -> None:
    with pytest.raises(ValueError, match="version"):
        parse("# 1\n", source="fca", document="fg23-5", version="2023-12")


def test_parse_returns_sectioned_document_with_sha256_over_markdown() -> None:
    md = "# Part A: Introduction\n\n## 1\n\nBody.\n"
    doc = parse(md, source="fca", document="fg23-5", version="v2023-12")
    assert isinstance(doc, SectionedDocument)
    assert doc.source == "fca"
    assert doc.document == "fg23-5"
    assert doc.version == "v2023-12"
    assert doc.raw_markdown == md
    assert doc.sha256 == hashlib.sha256(md.encode("utf-8")).hexdigest()


def test_parse_empty_markdown_returns_empty_sections() -> None:
    doc = parse("", source="pra", document="ss1-23", version="v2023-05")
    assert doc.sections == {}


# ---------------------------------------------------------------------------
# FG23/5 Parts A–E extraction — flipped from R2.1 xfail
# ---------------------------------------------------------------------------


def test_fg235_parts_abcd_extracted_from_sample_markdown() -> None:
    """FG23/5 Part A/B/D numeric subsections extract with Part-letter prefix."""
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
    assert doc.sections["A.1"].startswith("Preamble")
    assert doc.sections["B.2.2"].startswith("Level 2 criteria")


def test_fg235_part_e_and_deep_nesting_supported() -> None:
    """Parts up to E; three-level numeric paths like A.1.9 / D.4.1 (actual FG23/5)."""
    md = (
        "# Part A: Introduction\n\n"
        "## 1\n\n### 1.9\n\nProportionality level definition.\n\n"
        "# Part D: Guidance to firms in levels\n\n"
        "## 4\n\n### 4.1\n\nLevel one guidance.\n\n"
        "# Part E: Part-year staff\n\n"
        "## 5\n\n### 5.2\n\nSYSC 19D.3.35R application.\n"
    )
    doc = parse(md, source="fca", document="fg23-5", version="v2023-12")
    assert "A.1.9" in doc.sections
    assert "D.4.1" in doc.sections
    assert "E.5.2" in doc.sections


def test_fg225_chapter_paragraph_without_parts() -> None:
    """FG22/5 Consumer Duty uses chapter.paragraph numbering without Part letters."""
    md = (
        "# 4 The Consumer Principle\n\n"
        "## 4.13\n\nA prudent firm acts reasonably in the circumstances.\n\n"
        "# 7 Price and value outcome\n\n"
        "## 7.1\n\nFair value framework.\n"
    )
    doc = parse(md, source="fca", document="fg22-5", version="v2022-07")
    assert "4" in doc.sections
    assert "4.13" in doc.sections
    assert "7" in doc.sections
    assert "7.1" in doc.sections


# ---------------------------------------------------------------------------
# FG23/5 vs FG22/5 identity collision refusal — flipped from R2.1 xfail
# ---------------------------------------------------------------------------


def test_fg235_never_collides_with_fg225() -> None:
    """Consumer-Duty markdown claimed as FG23/5 is refused by parse()."""
    cd_markdown = (
        "# Part A: Introduction\n\n"
        "## 1\n\nThis finalised guidance explains the Consumer Duty "
        "(Principle 12) and PRIN 2A.\n"
    )
    with pytest.raises(ValueError, match="(?i)fg22-5|collision"):
        parse(cd_markdown, source="fca", document="fg23-5", version="v2023-12")


def test_fg225_cannot_claim_fg235_remuneration_content() -> None:
    """Symmetric: remuneration markdown claimed as FG22/5 is refused."""
    rem_markdown = (
        "# Part B: Proportionality levels\n\n"
        "## 2.2\n\nA dual-regulated firm with total assets exceeding £50bn "
        "falls into proportionality level one for SYSC 19D Remuneration Code "
        "material risk takers.\n"
    )
    with pytest.raises(ValueError, match="(?i)fg23-5|collision"):
        parse(rem_markdown, source="fca", document="fg22-5", version="v2022-07")


def test_fg235_allows_consumer_duty_mention_when_fg235_signals_also_present() -> None:
    """A passing Consumer Duty reference is fine if FG23/5 identity signals exist."""
    md = (
        "# Part A: Introduction\n\n"
        "## 1.1\n\nThis finalised guidance addresses proportionality level for "
        "dual-regulated firms under the SYSC 19D Remuneration Code. It is "
        "distinct from the Consumer Duty guidance (FG22/5).\n"
    )
    doc = parse(md, source="fca", document="fg23-5", version="v2023-12")
    assert "A.1.1" in doc.sections


def test_prin_tolerates_consumer_duty_mention() -> None:
    """PRIN legitimately contains PRIN 2A The Consumer Duty — not a confusable sibling."""
    md = (
        "# 2 The Principles\n\n"
        "## 2.1\n\nA firm must act with integrity (Principle 1).\n\n"
        "# 2A The Consumer Duty\n\n"
        "## 2A.1\n\nApplication of Principle 12.\n"
    )
    doc = parse(md, source="fca", document="prin", version="v2026-12")
    assert "2.1" in doc.sections
    assert "2A.1" in doc.sections


# ---------------------------------------------------------------------------
# PRIN grammar coverage — R2.6
# ---------------------------------------------------------------------------


def test_prin_handbook_section_and_provision() -> None:
    md = (
        "# 2 The Principles\n\n"
        "## 2.1\n\nFCA Principles 1-12.\n\n"
        "### 2.1.1\n\nPrinciple 1 (Integrity).\n"
    )
    doc = parse(md, source="fca", document="prin", version="v2026-12")
    assert "2.1" in doc.sections
    assert "2.1.1" in doc.sections


def test_prin_strips_rule_type_suffix_letters() -> None:
    """2A.1.17G / 2.1.1R / 2A.1.3UK all canonicalise to the numeric id."""
    md = (
        "# 2A The Consumer Duty\n\n"
        "## 2A.1.17G\n\nGuidance pointing to FG22/5.\n\n"
        "## 2.1.1R\n\nRule Principle 1.\n"
    )
    doc = parse(md, source="fca", document="prin", version="v2026-12")
    assert "2A.1.17" in doc.sections
    assert "2.1.1" in doc.sections
    # Suffixed form must NOT appear.
    assert "2A.1.17G" not in doc.sections
    assert "2.1.1R" not in doc.sections


# ---------------------------------------------------------------------------
# SS1/23 P-prefix zone switching — R2.6
# ---------------------------------------------------------------------------


def test_ss1_23_intro_chapter_stays_plain_numeric() -> None:
    """Chapter 1 Introduction paragraph 1.2 (scope) emits plain `1.2`."""
    md = (
        "# 1 Introduction\n\n"
        "## 1.2\n\nThe expectations are relevant to all regulated UK-incorporated "
        "banks, building societies, and PRA-designated investment firms with "
        "internal model approval.\n"
    )
    doc = parse(md, source="pra", document="ss1-23", version="v2023-05")
    assert "1.2" in doc.sections
    assert "P1.2" not in doc.sections


def test_ss1_23_principle_heading_switches_to_p_prefix() -> None:
    """`Principle 1` heading flips state and emits P-prefix for sub-principles."""
    md = (
        "# 1 Introduction\n\n"
        "## 1.2\n\nScope paragraph.\n\n"
        "# Principle 1\n\n"
        "## 1.1\n\nModel definition.\n\n"
        "## 1.2\n\nModel inventory.\n\n"
        "### 1.3.c\n\nLettered sub-principle.\n"
    )
    doc = parse(md, source="pra", document="ss1-23", version="v2023-05")
    # Intro paragraph stays plain
    assert "1.2" in doc.sections
    # Principle heading emits P1
    assert "P1" in doc.sections
    # Sub-principles get P-prefix; the scope `1.2` and principle `P1.2` are distinct
    assert "P1.1" in doc.sections
    assert "P1.2" in doc.sections
    assert "P1.3.c" in doc.sections
    assert doc.sections["1.2"].startswith("Scope")
    assert doc.sections["P1.2"].startswith("Model inventory")


def test_ss1_23_explicit_p_heading_also_switches_state() -> None:
    """`# P1 ...` heading (HTML-rendered form) also activates P-prefix zone."""
    md = "# P1 Model identification\n\n## 1.2\n\nModel inventory requirements.\n"
    doc = parse(md, source="pra", document="ss1-23", version="v2023-05")
    assert "P1" in doc.sections
    assert "P1.2" in doc.sections


# ---------------------------------------------------------------------------
# BoE MPR grammar — R2.6
# ---------------------------------------------------------------------------


def test_boe_mpr_recognises_monetary_policy_summary() -> None:
    md = (
        "# Monetary Policy Summary\n\n"
        "The MPC voted to maintain Bank Rate at 5.25%.\n\n"
        "# 1 The economic outlook\n\n"
        "## 1.1\n\nThe conditioning assumptions.\n"
    )
    doc = parse(md, source="boe", document="monetary-policy-report", version="v2024-05")
    assert "MPS" in doc.sections
    assert "1" in doc.sections
    assert "1.1" in doc.sections
    assert "Bank Rate" in doc.sections["MPS"]


# ---------------------------------------------------------------------------
# Generic grammar — EBA + BoE fallback — R2.6
# ---------------------------------------------------------------------------


def test_eba_generic_grammar_extracts_numeric_chapters() -> None:
    md = (
        "# 1 Subject matter\n\n"
        "## 1.1\n\nIntroduction.\n\n"
        "# 5 Supervisory outlier test\n\n"
        "## 5.1\n\nSOT definition.\n"
    )
    doc = parse(md, source="eba", document="irrbb-csrbb", version="v2022-10")
    assert "1" in doc.sections
    assert "1.1" in doc.sections
    assert "5" in doc.sections
    assert "5.1" in doc.sections


def test_boe_fsr_generic_grammar_accepts_keyword_section() -> None:
    """BoE FSR / working papers often open with `Foreword`, `Abstract`, etc."""
    md = "# Foreword\n\nIntroductory remarks.\n\n# 1 Risk overview\n\nSummary.\n"
    doc = parse(md, source="boe", document="financial-stability-report", version="v2024-06")
    assert "foreword" in doc.sections
    assert "1" in doc.sections


# ---------------------------------------------------------------------------
# Edge case: non-heading markdown returns empty section set
# ---------------------------------------------------------------------------


def test_parse_markdown_without_headings_yields_no_sections() -> None:
    md = "Just some prose with no headings at all.\n\nMore prose.\n"
    doc = parse(md, source="pra", document="ss1-23", version="v2023-05")
    assert doc.sections == {}
    assert doc.raw_markdown == md
