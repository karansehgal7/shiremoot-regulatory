"""R2.4 metadata enrichment smoke-test placeholders. All xfail until R2.4 ships."""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.metadata import (
    DOCTYPE_PREFIX_MAP,
    JURISDICTION_BY_SOURCE,
    enrich,
    infer_doctype,
)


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


@pytest.mark.xfail(reason="enrich() lands in R2.4 (PR #21)", strict=True)
def test_enrich_api_shape() -> None:
    result = enrich(None)
    assert result.jurisdiction in {"uk-pra", "uk-fca", "eu-eba", "uk-boe"}
