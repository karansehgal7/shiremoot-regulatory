"""R3 dense RAG baseline — section-boundary-aware chunking + embedding
wrapper + FAISS vector store + MMR reranker + top-k retrieve API."""

from __future__ import annotations

from shiremoot_regulatory.retrieve.chunking import (
    MAX_TOKENS_PER_CHUNK,
    RetrievalChunk,
    chunk_document,
    parse_chunk_id,
)
from shiremoot_regulatory.retrieve.embeddings import (
    DEFAULT_EMBEDDING_DIM,
    DEFAULT_MODEL_ID,
    BGEM3Embedder,
    Embedder,
)
from shiremoot_regulatory.retrieve.query import RetrievalResult, query
from shiremoot_regulatory.retrieve.reranker import DEFAULT_LAMBDA, mmr_rerank
from shiremoot_regulatory.retrieve.vector_store import SearchHit, VectorStore

__all__ = [
    "BGEM3Embedder",
    "DEFAULT_EMBEDDING_DIM",
    "DEFAULT_LAMBDA",
    "DEFAULT_MODEL_ID",
    "Embedder",
    "MAX_TOKENS_PER_CHUNK",
    "RetrievalChunk",
    "RetrievalResult",
    "SearchHit",
    "VectorStore",
    "chunk_document",
    "mmr_rerank",
    "parse_chunk_id",
    "query",
]
