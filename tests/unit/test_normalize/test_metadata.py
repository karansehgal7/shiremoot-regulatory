"""R2.5 metadata enrichment tests.

The R2.1 scaffold pinned five contract tests + one xfail-strict placeholder
(``test_enrich_api_shape``) that passed ``None`` to :func:`enrich`. At R2.5
ship, the placeholder is replaced by a real fixture-driven coverage suite
(flipped from xfail to passing) plus coverage for publication-date parsing,
internal-reference extraction, and error cases.
"""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.metadata import (
    DOCTYPE_PREFIX_MAP,
    JURISDICTION_BY_SOURCE,
    EnrichedMetadata,
    enrich,
    infer_doctype,
)
from shiremoot_regulatory.normalize.section_ids import SectionedDocument

# -----------------------------------------------------------------------
# Constants + infer_doctype — preserved from R2.1 scaffold
# -----------------------------------------------------------------------


def test_jurisdiction_map_covers_all_four_regulators() -> None:
    assert set(JURISDICTION_BY_SOURCE.keys()) == {"pra", "fca", "eba", "boe"}
    # Explicit jurisdiction tags (not just source slugs) — R3 retrieval needs
    # these to partition the index by legal regime.
    assert JURISDICTION_BY_SOURCE["pra"] == "uk-pra"
    assert JURISDICTION_BY_SOURCE["eba"] == "eu-eba"


def test_infer_doctype_maps_fg_prefix_to_finalised_guidance() -> None:
    assert infer_doctype("fg23-5") == "finalised-guidance"
    assert infer_doctype("fg22-5") == "finalised-guidance"


def test_infer_doctype_maps_ss_prefix_to_supervisory_statement() -> None:
    assert infer_doctype("ss1-23") == "supervisory-statement"
    assert infer_doctype("ss2-19") == "supervisory-statement"


def test_infer_doctype_falls_back_to_unknown() -> None:
    assert infer_doctype("mystery-doc") == "unknown"


def test_doctype_prefix_map_has_no_duplicate_values() -> None:
    """Two prefixes mapping to the same doctype is fine; a prefix mapping to two
    doctypes would be a bug (the first match in insertion order wins)."""
    assert len(DOCTYPE_PREFIX_MAP) == len(set(DOCTYPE_PREFIX_MAP.keys()))


# -----------------------------------------------------------------------
# enrich() — flipped from R2.1 scaffold xfail-strict to passing in R2.5
# -----------------------------------------------------------------------


def _make_document(
    source: str = "fca",
    document: str = "fg23-5",
    version: str = "v2023-12",
    sections: dict[str, str] | None = None,
    raw_markdown: str = "",
    sha256: str = "0" * 64,
) -> SectionedDocument:
    """Build a minimal SectionedDocument fixture for enrich() tests."""
    return SectionedDocument(
        source=source,
        document=document,
        version=version,
        sections=sections or {"A.1": "placeholder body"},
        raw_markdown=raw_markdown,
        sha256=sha256,
    )


def test_enrich_api_shape_fca_fg235() -> None:
    doc = _make_document()
    result = enrich(doc)
    assert isinstance(result, EnrichedMetadata)
    assert result.jurisdiction == "uk-fca"
    assert result.doctype == "finalised-guidance"
    assert result.publication_date == "2023-12-01"
    assert result.internal_references == ()


def test_enrich_api_shape_pra_ss123() -> None:
    doc = _make_document(source="pra", document="ss1-23", version="v2023-05")
    result = enrich(doc)
    assert result.jurisdiction == "uk-pra"
    assert result.doctype == "supervisory-statement"
    assert result.publication_date == "2023-05-01"


def test_enrich_api_shape_eba_irrbb() -> None:
    doc = _make_document(source="eba", document="irrbb-csrbb", version="v2022-05")
    result = enrich(doc)
    assert result.jurisdiction == "eu-eba"
    assert result.doctype == "guidelines"
    assert result.publication_date == "2022-05-01"


def test_enrich_api_shape_boe_fsr() -> None:
    doc = _make_document(
        source="boe",
        document="financial-stability-report",
        version="v2024-06",
    )
    result = enrich(doc)
    assert result.jurisdiction == "uk-boe"
    assert result.doctype == "unknown"
    assert result.publication_date == "2024-06-01"


# -----------------------------------------------------------------------
# Publication-date parsing
# -----------------------------------------------------------------------


def test_enrich_parses_year_only_version() -> None:
    """Pre-2020 archive docs may carry year-granular v<YYYY> instead of
    v<YYYY>-<MM>. Day pins to 01-01 under the scaffold convention."""
    doc = _make_document(version="v2019")
    result = enrich(doc)
    assert result.publication_date == "2019-01-01"


def test_enrich_returns_none_publication_date_for_malformed_version() -> None:
    """A version slug that does not match VERSION_RE yields publication_date=None
    rather than a parse exception, so downstream consumers can decide how to
    handle metadata-less docs."""
    doc = _make_document(version="invalid-version-string")
    result = enrich(doc)
    assert result.publication_date is None


# -----------------------------------------------------------------------
# Internal-reference extraction
# -----------------------------------------------------------------------


def test_enrich_extracts_internal_references_across_sources() -> None:
    body = (
        "This provision cross-references pra/ss1-23/v2023-05/2.4 and "
        "fca/fg22-5/v2022-07/C.1 for context on model-risk expectations."
    )
    doc = _make_document(raw_markdown=body)
    result = enrich(doc)
    assert result.internal_references == (
        "fca/fg22-5/v2022-07/C.1",
        "pra/ss1-23/v2023-05/2.4",
    )


def test_enrich_internal_references_are_sorted_and_deduplicated() -> None:
    body = (
        "pra/ss1-23/v2023-05/2.4 pra/ss1-23/v2023-05/2.4 "
        "fca/fg23-5/v2023-12/B.2.2 pra/ss2-19/v2019-04/1.1"
    )
    doc = _make_document(raw_markdown=body)
    result = enrich(doc)
    assert result.internal_references == (
        "fca/fg23-5/v2023-12/B.2.2",
        "pra/ss1-23/v2023-05/2.4",
        "pra/ss2-19/v2019-04/1.1",
    )


def test_enrich_ignores_references_with_unknown_document_slugs() -> None:
    """Unknown document slugs are dropped silently to prevent false positives
    from arbitrary-looking strings that happen to match the path-shaped
    regex (e.g. a fictitious ``pra/fake-doc/v2023-01/1.1`` in prose)."""
    body = "Valid: pra/ss1-23/v2023-05/2.4. Invalid: pra/not-a-real-slug/v2023-01/X.1."
    doc = _make_document(raw_markdown=body)
    result = enrich(doc)
    assert result.internal_references == ("pra/ss1-23/v2023-05/2.4",)


def test_enrich_returns_empty_references_when_body_has_none() -> None:
    doc = _make_document(raw_markdown="Prose with no section references at all.")
    result = enrich(doc)
    assert result.internal_references == ()


# -----------------------------------------------------------------------
# Error paths
# -----------------------------------------------------------------------


def test_enrich_rejects_unknown_source() -> None:
    doc = _make_document(source="not-a-regulator")
    with pytest.raises(ValueError, match="JURISDICTION_BY_SOURCE"):
        enrich(doc)
