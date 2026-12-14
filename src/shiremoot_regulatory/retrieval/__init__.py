"""Shiremoot Regulatory — retrieval module.

Scope: Dense RAG baseline with MMR reranker — the production retrieval system.

Populated at R-slice R3.

Submodules:
- chunking     : Section-boundary-aware chunking preserving rule hierarchy
- embeddings   : BGE-m3 and E5-large-v2 embedding model wrappers
- vectorstore  : FAISS vector store adapter; Qdrant backend optional
- reranker     : Maximal Marginal Relevance reranker for diversity
- retriever    : Top-level retrieve(query, k) API surfacing the baseline
"""

from __future__ import annotations

__all__: list[str] = []
