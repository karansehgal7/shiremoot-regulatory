"""R3 embedding wrapper tests — Protocol compliance + lazy loading."""

from __future__ import annotations

import numpy as np

from shiremoot_regulatory.retrieve.embeddings import (
    DEFAULT_EMBEDDING_DIM,
    DEFAULT_MODEL_ID,
    BGEM3Embedder,
    Embedder,
)
from tests.unit.test_retrieve._fakes import HashEmbedder


def test_default_model_identifier_is_bge_m3() -> None:
    assert DEFAULT_MODEL_ID == "BAAI/bge-m3"


def test_default_embedding_dim_matches_bge_m3() -> None:
    assert DEFAULT_EMBEDDING_DIM == 1024


def test_bgem3_embedder_does_not_load_model_at_construction() -> None:
    """Instantiating BGEM3Embedder must not trigger a HuggingFace download.
    Lazy loading is a load-bearing contract for CI + mypy + pytest discovery."""
    embedder = BGEM3Embedder()
    # Accessing dim must not load the model either.
    assert embedder.dim == DEFAULT_EMBEDDING_DIM
    # Internal state check: the model handle should still be None.
    assert embedder._model is None


def test_hash_embedder_satisfies_embedder_protocol() -> None:
    """HashEmbedder is a deterministic fake used across other R3 test files;
    this test pins that it satisfies the Protocol structurally."""
    embedder: Embedder = HashEmbedder(dim=16)
    assert embedder.dim == 16
    vectors = embedder.embed(["a", "b"])
    assert vectors.shape == (2, 16)
    assert vectors.dtype == np.float32


def test_hash_embedder_is_deterministic() -> None:
    embedder = HashEmbedder(dim=16)
    first = embedder.embed(["regulatory text"])
    second = embedder.embed(["regulatory text"])
    np.testing.assert_array_equal(first, second)


def test_hash_embedder_distinguishes_different_strings() -> None:
    embedder = HashEmbedder(dim=16)
    vectors = embedder.embed(["alpha regulatory clause", "beta discussion paper"])
    similarity = float(vectors[0] @ vectors[1])
    # Not asserting orthogonality (hashes can collide in a 16-dim space) —
    # just asserting the vectors are not literally identical.
    assert similarity < 0.999


def test_hash_embedder_returns_empty_matrix_for_empty_input() -> None:
    embedder = HashEmbedder(dim=16)
    vectors = embedder.embed([])
    assert vectors.shape == (0, 16)


def test_hash_embedder_produces_l2_normalised_vectors() -> None:
    embedder = HashEmbedder(dim=32)
    vectors = embedder.embed(["one", "two", "three"])
    norms = np.linalg.norm(vectors, axis=1)
    np.testing.assert_allclose(norms, np.ones(3), atol=1e-5)
