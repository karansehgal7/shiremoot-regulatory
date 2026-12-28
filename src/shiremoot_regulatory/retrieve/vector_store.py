"""
vector_store.py
===============

R3 scope: FAISS-backed vector store with manifest-SHA keying.

A :class:`VectorStore` holds the chunk embeddings, their chunk-ids, and
the raw text needed to reconstruct :class:`RetrievalResult` objects at
query time. The index itself is a FAISS ``IndexFlatIP`` because at R3
baseline scale (expected O(100-1000) chunks across R1's 12 canonical
regulator URLs) exact inner-product search is faster than any
approximate index's setup cost.

On-disk persistence lives at ``.faiss_cache/<manifest_sha256>/`` so
reusing the same corpus across sessions costs only the manifest-SHA
check, not a full rebuild. Rebuilds are triggered whenever the manifest
SHA changes — this is the R2/R3 contract: the manifest is the source of
truth for "which corpus version is retrievable right now."
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

import faiss
import numpy as np

from shiremoot_regulatory.retrieve.chunking import RetrievalChunk

if TYPE_CHECKING:
    from numpy.typing import NDArray

    from shiremoot_regulatory.retrieve.embeddings import Embedder


@dataclass(frozen=True)
class SearchHit:
    """A single ``(chunk, score)`` pair returned by the vector store.

    Score is inner-product similarity on L2-normalised vectors; higher
    means more similar. Range is ``[-1.0, 1.0]`` for cosine-equivalent
    matching, but typical retrieval scores lie in ``[0.0, 1.0]``.
    """

    chunk: RetrievalChunk
    score: float


class VectorStore:
    """FAISS IndexFlatIP wrapping chunk vectors + their RetrievalChunk metadata.

    Thread-safety: not thread-safe; callers requiring parallel queries
    must either use external locking or instantiate one store per thread
    (the FAISS index is cheap to copy).
    """

    def __init__(self, embedder: Embedder) -> None:
        self._embedder = embedder
        # Typed as Any because faiss has no py.typed stubs and
        # faiss.read_index returns the base Index class while
        # IndexFlatIP() returns IndexFlatIP; widening to Any avoids
        # mypy flagging the load() reassignment.
        self._index: Any = None
        self._chunks: list[RetrievalChunk] = []

    @property
    def size(self) -> int:
        return len(self._chunks)

    def build(self, chunks: list[RetrievalChunk]) -> None:
        """Embed ``chunks`` and populate the FAISS index.

        Overwrites any previously-built state. The embedder's vector
        dimension defines the FAISS index dimension; mixing embedders
        across a single store's lifetime requires a rebuild.
        """
        self._chunks = list(chunks)
        if not self._chunks:
            self._index = faiss.IndexFlatIP(self._embedder.dim)
            return
        texts = [c.text for c in self._chunks]
        vectors = self._embedder.embed(texts)
        if vectors.shape != (len(self._chunks), self._embedder.dim):
            raise ValueError(
                f"embedder returned shape {vectors.shape}; expected "
                f"({len(self._chunks)}, {self._embedder.dim})"
            )
        self._index = faiss.IndexFlatIP(self._embedder.dim)
        self._index.add(vectors)

    def search(self, query_vector: NDArray[np.float32], top_k: int) -> list[SearchHit]:
        """Search the index for the ``top_k`` closest chunks to ``query_vector``.

        Returns results in descending score order. If the store has fewer
        than ``top_k`` chunks, returns all of them.
        """
        if self._index is None:
            raise RuntimeError("VectorStore.search called before build(); call build(chunks) first")
        if top_k <= 0:
            raise ValueError(f"top_k must be positive; got {top_k}")
        if self.size == 0:
            return []
        if query_vector.shape != (self._embedder.dim,):
            raise ValueError(
                f"query_vector has shape {query_vector.shape}; expected ({self._embedder.dim},)"
            )
        effective_top_k = min(top_k, self.size)
        reshaped = query_vector.reshape(1, -1).astype(np.float32)
        scores, indices = self._index.search(reshaped, effective_top_k)
        hits: list[SearchHit] = []
        for score, index in zip(scores[0], indices[0], strict=True):
            if index == -1:
                continue
            hits.append(SearchHit(chunk=self._chunks[int(index)], score=float(score)))
        return hits

    @staticmethod
    def manifest_sha(chunks: list[RetrievalChunk]) -> str:
        """Compute a stable SHA-256 over ``chunks`` content for cache keying.

        The hash is deterministic across equal-content chunk lists in the
        same order; downstream callers decide whether to sort first (R5
        GRPO expects sorted-by-chunk_id for reproducibility).
        """
        hasher = hashlib.sha256()
        for chunk in chunks:
            hasher.update(chunk.chunk_id.encode("utf-8"))
            hasher.update(b"\0")
            hasher.update(chunk.text.encode("utf-8"))
            hasher.update(b"\n")
        return hasher.hexdigest()

    def save(self, cache_root: Path, manifest_sha: str) -> Path:
        """Persist the index + chunk metadata to a manifest-keyed cache dir.

        Returns the cache directory path. Overwrites any existing cache
        at the same manifest SHA because an identical SHA implies
        identical content by the hash's collision resistance.
        """
        if self._index is None:
            raise RuntimeError("VectorStore.save called before build()")
        cache_dir = cache_root / manifest_sha
        cache_dir.mkdir(parents=True, exist_ok=True)
        faiss.write_index(self._index, str(cache_dir / "index.faiss"))
        metadata = [
            {
                "chunk_id": c.chunk_id,
                "section_id": c.section_id,
                "sub_chunk_index": c.sub_chunk_index,
                "text": c.text,
            }
            for c in self._chunks
        ]
        with (cache_dir / "chunks.json").open("w", encoding="utf-8") as handle:
            json.dump(metadata, handle, ensure_ascii=False, indent=2)
        return cache_dir

    def load(self, cache_root: Path, manifest_sha: str) -> bool:
        """Load a previously saved index. Returns True on success, False if
        the cache dir is missing or incomplete (caller should rebuild)."""
        cache_dir = cache_root / manifest_sha
        index_path = cache_dir / "index.faiss"
        chunks_path = cache_dir / "chunks.json"
        if not index_path.exists() or not chunks_path.exists():
            return False
        self._index = faiss.read_index(str(index_path))
        with chunks_path.open(encoding="utf-8") as handle:
            raw = json.load(handle)
        self._chunks = [
            RetrievalChunk(
                chunk_id=entry["chunk_id"],
                section_id=entry["section_id"],
                sub_chunk_index=int(entry["sub_chunk_index"]),
                text=entry["text"],
            )
            for entry in raw
        ]
        return True
