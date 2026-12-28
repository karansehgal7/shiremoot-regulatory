"""
runner.py
=========

R4 scope: evaluate any retriever against the benchmark.

A retriever is any callable ``(question: str) -> Sequence[str]`` returning
section ids or chunk ids, best first. :func:`make_r3_retriever` adapts the
R3 dense-RAG ``query()`` API to that shape; other baselines (BM25, a
hybrid, an R5 policy's retrieval step) plug in the same way, so the report
format stays comparable across R3, R5 and R8 ablations.

Negative pairs (no answer in the corpus) are excluded from the relevance
metrics and counted separately; measuring abstention needs a score
threshold, which is an R5 decision.  # TODO(R5)
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from shiremoot_regulatory.evaluation.benchmark import BenchmarkQAPair
from shiremoot_regulatory.evaluation.metrics import (
    AggregateScore,
    PairScore,
    aggregate,
    score_pair,
)

if TYPE_CHECKING:
    from shiremoot_regulatory.retrieve.embeddings import Embedder
    from shiremoot_regulatory.retrieve.vector_store import VectorStore

Retriever = Callable[[str], Sequence[str]]


@dataclass(frozen=True)
class BenchmarkReport:
    """Overall and per-slice scores for one retriever run."""

    k: int
    overall: AggregateScore
    by_tier: dict[str, AggregateScore]
    by_jurisdiction: dict[str, AggregateScore]
    by_question_type: dict[str, AggregateScore]
    pair_scores: tuple[PairScore, ...]
    n_negative_pairs: int
    retrieved_for_negatives: dict[str, tuple[str, ...]] = field(default_factory=dict)


def _group(
    pairs: Sequence[BenchmarkQAPair],
    scores: dict[str, PairScore],
    key: Callable[[BenchmarkQAPair], str],
) -> dict[str, AggregateScore]:
    buckets: dict[str, list[PairScore]] = defaultdict(list)
    for pair in pairs:
        buckets[key(pair)].append(scores[pair.qa_id])
    return {name: aggregate(bucket) for name, bucket in sorted(buckets.items())}


def evaluate(
    retriever: Retriever, pairs: Sequence[BenchmarkQAPair], k: int = 10
) -> BenchmarkReport:
    """Run ``retriever`` on every pair and score the non-negative ones at cutoff ``k``."""
    positives = [p for p in pairs if not p.is_negative]
    negatives = [p for p in pairs if p.is_negative]

    scores: dict[str, PairScore] = {}
    for pair in positives:
        scores[pair.qa_id] = score_pair(pair, retriever(pair.question), k=k)

    retrieved_for_negatives = {
        pair.qa_id: tuple(retriever(pair.question))[:k] for pair in negatives
    }

    return BenchmarkReport(
        k=k,
        overall=aggregate(list(scores.values())),
        by_tier=_group(positives, scores, lambda p: p.tier),
        by_jurisdiction=_group(positives, scores, lambda p: p.jurisdiction),
        by_question_type=_group(positives, scores, lambda p: p.question_type),
        pair_scores=tuple(scores[p.qa_id] for p in positives),
        n_negative_pairs=len(negatives),
        retrieved_for_negatives=retrieved_for_negatives,
    )


def make_r3_retriever(
    store: VectorStore,
    embedder: Embedder,
    top_k: int = 10,
    mmr_lambda: float | None = None,
) -> Retriever:
    """Adapt the R3 ``retrieve.query()`` API into a benchmark :data:`Retriever`.

    The import is local so that importing the evaluation package does not
    pull in FAISS / sentence-transformers.
    """
    from shiremoot_regulatory.retrieve.query import query
    from shiremoot_regulatory.retrieve.reranker import DEFAULT_LAMBDA

    lam = DEFAULT_LAMBDA if mmr_lambda is None else mmr_lambda

    def _retrieve(question: str) -> list[str]:
        results = query(question, store, embedder, top_k=top_k, mmr_lambda=lam)
        return [r.chunk_id for r in results]

    return _retrieve
