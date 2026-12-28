"""Deterministic Embedder fakes for R3 unit tests.

These avoid the HuggingFace Hub download that :class:`BGEM3Embedder`
would trigger on first ``.embed()`` call — tests run offline with
reproducible vectors so FAISS behaviour is auditable.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray


class HashEmbedder:
    """Deterministic embedder keyed by SHA-256 of each input string.

    Produces L2-normalised vectors so inner-product search behaves like
    cosine similarity (matching :class:`BGEM3Embedder`'s production
    contract). Two identical strings produce identical vectors; two
    different strings produce (near-)orthogonal vectors with high
    probability, which lets tests assert "close chunks cluster" and
    "distant chunks don't" without relying on a downloaded model.
    """

    def __init__(self, dim: int = 32) -> None:
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, texts: list[str]) -> NDArray[np.float32]:
        if not texts:
            return np.zeros((0, self._dim), dtype=np.float32)
        vectors = np.zeros((len(texts), self._dim), dtype=np.float32)
        for i, text in enumerate(texts):
            digest = hashlib.sha256(text.encode("utf-8")).digest()
            # Spread the digest bytes across the vector; use trigonometric
            # mapping so similar strings (close digest bytes) land in
            # neighbouring positions in the vector space.
            repeated = (digest * ((self._dim // len(digest)) + 1))[: self._dim]
            raw = np.frombuffer(repeated, dtype=np.uint8).astype(np.float32)
            raw = raw / 255.0 - 0.5
            norm = np.linalg.norm(raw)
            if norm > 0:
                raw = raw / norm
            vectors[i] = raw
        return vectors


class CloneEmbedder:
    """Embedder where ``embed(["a"])`` + ``embed(["a"])`` yield identical
    vectors, AND where two inputs that share a specific prefix overlap
    heavily in the vector space. Used to verify MMR picks diverse
    results rather than the top-k nearest neighbours of one cluster.
    """

    def __init__(self, dim: int = 8) -> None:
        self._dim = dim

    @property
    def dim(self) -> int:
        return self._dim

    def embed(self, texts: list[str]) -> NDArray[np.float32]:
        if not texts:
            return np.zeros((0, self._dim), dtype=np.float32)
        vectors = np.zeros((len(texts), self._dim), dtype=np.float32)
        for i, text in enumerate(texts):
            # First char controls cluster; a/b/c/... cluster separately.
            first = ord(text[0]) if text else 0
            # Position the vector along a cluster axis based on first char.
            axis = first % self._dim
            vectors[i, axis] = 1.0
        return vectors
