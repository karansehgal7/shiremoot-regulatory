"""
embeddings.py
=============

R3 scope: embedding backend wrapper.

Defines the :class:`Embedder` Protocol and a lazy-loading
:class:`BGEM3Embedder` default implementation. R6 swaps backends
(E5-large-v2, domain fine-tuned variants, hybrid dense+sparse) by
implementing the Protocol — the vector store and query API consume
the Protocol only, never a concrete class, so swapping is a
one-line change at the call site.

Model-choice rationale (locked 28 Dec 2026): BGE-m3 as default because
its 8192-token context fits long PRA SS1/23 and FG23/5 sections without
truncation, multilingual support handles future EU EBA corpora without
re-engineering, and the multi-vector (dense + sparse + ColBERT) native
API gives R5 GRPO a forward-compatible hybrid retrieval hook.
E5-large-v2 stays as the first comparator at R6 benchmark time.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Final, Protocol

import numpy as np

if TYPE_CHECKING:
    from numpy.typing import NDArray

#: Default embedding model identifier. Downloaded from HuggingFace Hub on
#: first use of :class:`BGEM3Embedder`.
DEFAULT_MODEL_ID: Final[str] = "BAAI/bge-m3"

#: Vector dimension produced by the default model. Kept as a constant so
#: callers can size FAISS indexes before any embedding pass runs.
DEFAULT_EMBEDDING_DIM: Final[int] = 1024


class Embedder(Protocol):
    """Protocol for embedding backends.

    Any object exposing a ``dim`` property returning an ``int`` and an
    ``embed(texts: list[str]) -> NDArray[np.float32]`` method satisfies
    the Protocol. Unit tests inject deterministic fakes; production uses
    :class:`BGEM3Embedder` or an R6-swapped alternative.
    """

    @property
    def dim(self) -> int: ...

    def embed(self, texts: list[str]) -> NDArray[np.float32]: ...


class BGEM3Embedder:
    """Lazy-loading BGE-m3 embedder.

    The sentence-transformers model is loaded on the first
    :meth:`embed` call rather than at construction so that scripts
    that import this module (CI collection, mypy static analysis,
    pytest discovery) do not trigger a HuggingFace Hub download.

    Thread-safety: not thread-safe; callers requiring parallel
    inference must instantiate one embedder per thread.
    """

    def __init__(
        self,
        model_id: str = DEFAULT_MODEL_ID,
        dim: int = DEFAULT_EMBEDDING_DIM,
    ) -> None:
        self._model_id = model_id
        self._dim = dim
        self._model: Any | None = None

    @property
    def dim(self) -> int:
        return self._dim

    def _ensure_loaded(self) -> Any:
        if self._model is None:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(self._model_id)
        return self._model

    def embed(self, texts: list[str]) -> NDArray[np.float32]:
        """Embed a batch of texts into a dense matrix of float32 vectors.

        The output is L2-normalised so inner-product similarity (used by
        the vector store's FAISS IndexFlatIP) matches cosine similarity.
        """
        if not texts:
            return np.zeros((0, self._dim), dtype=np.float32)

        model = self._ensure_loaded()
        # sentence-transformers lacks type stubs; mypy treats the import as
        # Any via [[tool.mypy.overrides]] ignore_missing_imports (see
        # pyproject.toml). Runtime contract: encode returns a numpy array
        # of shape (len(texts), self._dim) under the kwargs supplied.
        raw = model.encode(
            texts,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        return np.asarray(raw, dtype=np.float32)
