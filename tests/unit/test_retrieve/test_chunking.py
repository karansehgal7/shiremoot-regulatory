"""R3 chunking tests — section-boundary-aware + provenance round-trip."""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.section_ids import SectionedDocument
from shiremoot_regulatory.retrieve.chunking import (
    MAX_TOKENS_PER_CHUNK,
    chunk_document,
    parse_chunk_id,
)


def _make_document(sections: dict[str, str]) -> SectionedDocument:
    return SectionedDocument(
        source="fca",
        document="fg23-5",
        version="v2023-12",
        sections=sections,
        raw_markdown="\n\n".join(sections.values()),
        sha256="0" * 64,
    )


def test_short_section_becomes_single_chunk() -> None:
    doc = _make_document({"A.1": "A short Part A section with one paragraph."})
    chunks = chunk_document(doc)
    assert len(chunks) == 1
    assert chunks[0].chunk_id == "fca/fg23-5/v2023-12/A.1#0"
    assert chunks[0].section_id == "fca/fg23-5/v2023-12/A.1"
    assert chunks[0].sub_chunk_index == 0


def test_long_section_splits_into_multiple_sub_chunks() -> None:
    long_paragraph = "A very long regulatory paragraph. " * 60
    doc = _make_document({"B.2.2": "\n\n".join([long_paragraph] * 5)})
    chunks = chunk_document(doc)
    assert len(chunks) > 1, "Long section should produce multiple sub-chunks"
    assert all(c.section_id == "fca/fg23-5/v2023-12/B.2.2" for c in chunks)
    assert [c.sub_chunk_index for c in chunks] == list(range(len(chunks)))


def test_chunk_id_round_trips_via_parse() -> None:
    doc = _make_document({"B.2.2": "Content."})
    chunks = chunk_document(doc)
    section_id, sub_index = parse_chunk_id(chunks[0].chunk_id)
    assert section_id == "fca/fg23-5/v2023-12/B.2.2"
    assert sub_index == 0


def test_chunks_from_multiple_sections_preserve_section_ids() -> None:
    doc = _make_document(
        {
            "A.1": "Introduction to the guidance.",
            "B.2.2": "Proportionality level definitions.",
            "D.3": "Guidance to firms in level 3.",
        }
    )
    chunks = chunk_document(doc)
    section_ids = {c.section_id for c in chunks}
    assert section_ids == {
        "fca/fg23-5/v2023-12/A.1",
        "fca/fg23-5/v2023-12/B.2.2",
        "fca/fg23-5/v2023-12/D.3",
    }


def test_parse_chunk_id_rejects_missing_separator() -> None:
    with pytest.raises(ValueError, match="missing sub-chunk separator"):
        parse_chunk_id("fca/fg23-5/v2023-12/A.1")


def test_parse_chunk_id_rejects_non_integer_suffix() -> None:
    with pytest.raises(ValueError, match="non-integer sub-chunk"):
        parse_chunk_id("fca/fg23-5/v2023-12/A.1#notanint")


def test_parse_chunk_id_rejects_negative_index() -> None:
    with pytest.raises(ValueError, match="negative sub-chunk index"):
        parse_chunk_id("fca/fg23-5/v2023-12/A.1#-1")


def test_sub_chunks_fit_token_budget() -> None:
    """Each sub-chunk's estimated token count should respect MAX_TOKENS_PER_CHUNK."""
    paragraph = "Regulatory paragraph. " * 100
    doc = _make_document({"B.2.2": "\n\n".join([paragraph] * 4)})
    chunks = chunk_document(doc)
    # Allow a small slack because a single paragraph may already exceed the
    # budget — in that case the sub-chunk is intentionally one paragraph.
    for chunk in chunks:
        estimated_tokens = max(1, len(chunk.text) // 4)
        assert estimated_tokens <= MAX_TOKENS_PER_CHUNK * 2, (
            f"sub-chunk estimated tokens {estimated_tokens} exceeds 2x budget"
        )
