"""R3 VectorStore tests — build, search, save, load, manifest-SHA keying."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from shiremoot_regulatory.retrieve.chunking import RetrievalChunk
from shiremoot_regulatory.retrieve.vector_store import VectorStore
from tests.unit.test_retrieve._fakes import HashEmbedder


def _make_chunks() -> list[RetrievalChunk]:
    return [
        RetrievalChunk(
            chunk_id=f"fca/fg23-5/v2023-12/A.{i}#0",
            section_id=f"fca/fg23-5/v2023-12/A.{i}",
            sub_chunk_index=0,
            text=f"Part A section {i} content on proportionality.",
        )
        for i in range(1, 6)
    ]


def test_build_populates_index_and_chunks() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    store.build(_make_chunks())
    assert store.size == 5


def test_build_with_empty_chunk_list_leaves_index_empty() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    store.build([])
    assert store.size == 0


def test_search_returns_top_k_hits_in_descending_score_order() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    chunks = _make_chunks()
    store.build(chunks)
    query_vector = HashEmbedder(dim=32).embed([chunks[2].text])[0]
    hits = store.search(query_vector, top_k=3)
    assert len(hits) == 3
    # Highest-scored result should be the chunk matching the query text.
    assert hits[0].chunk.chunk_id == chunks[2].chunk_id
    for prev, nxt in zip(hits[:-1], hits[1:], strict=True):
        assert prev.score >= nxt.score


def test_search_respects_top_k_cap_when_larger_than_size() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    chunks = _make_chunks()
    store.build(chunks)
    query_vector = HashEmbedder(dim=32).embed([chunks[0].text])[0]
    hits = store.search(query_vector, top_k=100)
    assert len(hits) == len(chunks)


def test_search_on_empty_store_returns_empty_list() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    store.build([])
    query_vector = HashEmbedder(dim=32).embed(["any query"])[0]
    assert store.search(query_vector, top_k=5) == []


def test_search_before_build_raises_runtime_error() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    query_vector = HashEmbedder(dim=32).embed(["query"])[0]
    with pytest.raises(RuntimeError, match="before build"):
        store.search(query_vector, top_k=5)


def test_search_rejects_non_positive_top_k() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    store.build(_make_chunks())
    query_vector = HashEmbedder(dim=32).embed(["query"])[0]
    with pytest.raises(ValueError, match="top_k must be positive"):
        store.search(query_vector, top_k=0)


def test_search_rejects_mis_shaped_query_vector() -> None:
    store = VectorStore(HashEmbedder(dim=32))
    store.build(_make_chunks())
    # Wrong dimension.
    with pytest.raises(ValueError, match="query_vector has shape"):
        store.search(np.zeros(10, dtype=np.float32), top_k=5)


def test_manifest_sha_is_deterministic_for_equal_chunks() -> None:
    first = VectorStore.manifest_sha(_make_chunks())
    second = VectorStore.manifest_sha(_make_chunks())
    assert first == second


def test_manifest_sha_differs_when_chunk_content_changes() -> None:
    first = VectorStore.manifest_sha(_make_chunks())
    other = _make_chunks()[:4] + [
        RetrievalChunk(
            chunk_id="fca/fg23-5/v2023-12/A.5#0",
            section_id="fca/fg23-5/v2023-12/A.5",
            sub_chunk_index=0,
            text="DIFFERENT CONTENT",
        )
    ]
    second = VectorStore.manifest_sha(other)
    assert first != second


def test_save_then_load_round_trips_chunks_and_search(tmp_path: Path) -> None:
    chunks = _make_chunks()
    store = VectorStore(HashEmbedder(dim=32))
    store.build(chunks)
    manifest_sha = VectorStore.manifest_sha(chunks)
    cache_dir = store.save(tmp_path, manifest_sha)
    assert (cache_dir / "index.faiss").exists()
    assert (cache_dir / "chunks.json").exists()

    reloaded = VectorStore(HashEmbedder(dim=32))
    assert reloaded.load(tmp_path, manifest_sha) is True
    assert reloaded.size == len(chunks)
    # A query after loading should still find the top match.
    query_vector = HashEmbedder(dim=32).embed([chunks[1].text])[0]
    hits = reloaded.search(query_vector, top_k=1)
    assert hits[0].chunk.chunk_id == chunks[1].chunk_id


def test_load_returns_false_when_cache_missing(tmp_path: Path) -> None:
    store = VectorStore(HashEmbedder(dim=32))
    assert store.load(tmp_path, "0" * 64) is False
