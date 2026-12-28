"""R3 query() integration tests — compose chunking + embedding + search + MMR."""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.metadata import EnrichedMetadata, enrich
from shiremoot_regulatory.normalize.section_ids import SectionedDocument
from shiremoot_regulatory.retrieve import (
    RetrievalResult,
    VectorStore,
    chunk_document,
    query,
)
from tests.unit.test_retrieve._fakes import CloneEmbedder, HashEmbedder


def _build_three_doc_store(embedder_dim: int = 32) -> VectorStore:
    """Build a VectorStore from 3 synthetic SectionedDocuments across 3 regulators."""
    docs = [
        SectionedDocument(
            source="fca",
            document="fg23-5",
            version="v2023-12",
            sections={
                "A.1": "Introduction to proportionality guidance under SYSC 19D.",
                "B.2.2": "Proportionality level definitions for dual-regulated firms.",
                "D.3": "Guidance to firms in proportionality level three.",
            },
            raw_markdown="",
            sha256="0" * 64,
        ),
        SectionedDocument(
            source="pra",
            document="ss1-23",
            version="v2023-05",
            sections={
                "2.4": "Model inventory documentation requirements under SS1/23.",
                "3.1": "Scope of model risk management expectations.",
            },
            raw_markdown="",
            sha256="1" * 64,
        ),
        SectionedDocument(
            source="eba",
            document="irrbb-csrbb",
            version="v2022-05",
            sections={
                "5.1": "EBA IRRBB chapter 5 section 1 on supervisory outlier tests.",
            },
            raw_markdown="",
            sha256="2" * 64,
        ),
    ]
    chunks = []
    for doc in docs:
        chunks.extend(chunk_document(doc))
    store = VectorStore(HashEmbedder(dim=embedder_dim))
    store.build(chunks)
    return store


def test_query_returns_retrieval_result_objects() -> None:
    store = _build_three_doc_store()
    embedder = HashEmbedder(dim=32)
    results = query("model inventory documentation", store, embedder, top_k=3)
    assert len(results) == 3
    assert all(isinstance(r, RetrievalResult) for r in results)


def test_query_respects_top_k_argument() -> None:
    store = _build_three_doc_store()
    embedder = HashEmbedder(dim=32)
    results_two = query("proportionality guidance", store, embedder, top_k=2)
    results_five = query("proportionality guidance", store, embedder, top_k=5)
    assert len(results_two) == 2
    assert len(results_five) == 5


def test_query_returns_empty_list_for_empty_store() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    store.build([])
    embedder = HashEmbedder(dim=32)
    assert query("any query", store, embedder, top_k=5) == []


def test_query_rejects_non_positive_top_k() -> None:
    store = _build_three_doc_store()
    embedder = HashEmbedder(dim=32)
    with pytest.raises(ValueError, match="top_k must be positive"):
        query("q", store, embedder, top_k=0)


def test_query_result_preserves_section_id_provenance() -> None:
    store = _build_three_doc_store()
    embedder = HashEmbedder(dim=32)
    results = query("introduction to proportionality", store, embedder, top_k=3)
    for result in results:
        # chunk_id must round-trip to (section_id, sub_chunk_index).
        assert result.chunk_id.startswith(result.section_id)
        assert result.section_id.count("/") == 3  # source/document/version/section


def test_query_attaches_metadata_when_provided() -> None:
    store = _build_three_doc_store()
    embedder = HashEmbedder(dim=32)
    metadata = enrich(
        SectionedDocument(
            source="fca",
            document="fg23-5",
            version="v2023-12",
            sections={"A.1": "x"},
            raw_markdown="",
            sha256="0" * 64,
        )
    )
    metadata_map = {
        "fca/fg23-5/v2023-12/A.1": metadata,
        "fca/fg23-5/v2023-12/B.2.2": metadata,
        "fca/fg23-5/v2023-12/D.3": metadata,
    }
    results = query(
        "proportionality guidance",
        store,
        embedder,
        top_k=3,
        metadata_by_section_id=metadata_map,
    )
    fca_results = [r for r in results if r.section_id.startswith("fca/")]
    assert fca_results
    for result in fca_results:
        assert isinstance(result.enriched_metadata, EnrichedMetadata)
        assert result.enriched_metadata.jurisdiction == "uk-fca"


def test_query_metadata_is_none_when_section_id_not_mapped() -> None:
    store = _build_three_doc_store()
    embedder = HashEmbedder(dim=32)
    # Partial metadata map — only one section_id covered.
    partial = {
        "fca/fg23-5/v2023-12/A.1": enrich(
            SectionedDocument(
                source="fca",
                document="fg23-5",
                version="v2023-12",
                sections={"A.1": "x"},
                raw_markdown="",
                sha256="0" * 64,
            )
        ),
    }
    results = query("any query", store, embedder, top_k=6, metadata_by_section_id=partial)
    uncovered = [r for r in results if r.section_id != "fca/fg23-5/v2023-12/A.1"]
    assert uncovered
    for result in uncovered:
        assert result.enriched_metadata is None


def test_query_mmr_diversity_across_clusters() -> None:
    """With the CloneEmbedder clustering by first character, MMR at low lambda
    should return chunks from multiple clusters rather than one tight cluster."""
    docs = [
        SectionedDocument(
            source="fca",
            document="fg23-5",
            version="v2023-12",
            sections={f"A.{i}": f"alpha text {i}" for i in range(1, 4)},
            raw_markdown="",
            sha256="0" * 64,
        ),
        SectionedDocument(
            source="pra",
            document="ss1-23",
            version="v2023-05",
            sections={f"{i}.0": f"beta text {i}" for i in range(1, 3)},
            raw_markdown="",
            sha256="1" * 64,
        ),
    ]
    chunks = []
    for doc in docs:
        chunks.extend(chunk_document(doc))
    embedder = CloneEmbedder(dim=8)
    store = VectorStore(embedder)
    store.build(chunks)
    # Query for alpha so first pick is an alpha cluster chunk; MMR at
    # lambda=0.0 should then diversify to beta cluster.
    results = query("alpha query", store, embedder, top_k=2, mmr_lambda=0.0)
    section_prefixes = {r.section_id.split("/")[0] for r in results}
    assert section_prefixes == {"fca", "pra"}
