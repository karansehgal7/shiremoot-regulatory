"""
metrics.py
==========

R4 scope: retrieval metrics over hierarchical section-id ground truth.

Matching rule (``relevance_gain``) for a retrieved section against a
target:

* different ``source/document`` or different version  -> 0.0
* document-level target (``section is None``)          -> 1.0
* same section, or retrieved is a descendant of target -> 1.0
  (``P1.3.c`` retrieved for target ``P1.3`` is more specific, still
  inside the answer)
* retrieved is an ancestor of target                   -> ANCESTOR_GAIN
  (``P1`` retrieved for target ``P1.3`` points at the right region
  but makes the reader search for the answer)
* anything else (siblings, other sections)             -> 0.0

A version mismatch scores zero on purpose: retrieving the 2020 version
of a statement for a question pinned to the 2019 snapshot is a
temporal-validity error, not a near miss.

Each target is credited at most once ("consume-once"): when several
retrieved sections match the same target (e.g. many sections of a
document-level target), only the best-ranked one earns gain. This keeps
nDCG in ``[0, 1]`` and stops sub-chunk floods from inflating scores.

Retrieved ids may be chunk ids (``section_id#n``); they are reduced to
section ids and de-duplicated, keeping the first (highest-ranked)
occurrence.

Generation metrics (faithfulness, citation accuracy) depend on R5 GRPO
outputs and are out of scope here.  # TODO(R5)
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Final

from shiremoot_regulatory.evaluation.benchmark import BenchmarkQAPair, GroundTruthTarget

#: Partial credit when the retrieved section is a strict ancestor of the target.
ANCESTOR_GAIN: Final[float] = 0.5

_CHUNK_SEP: Final[str] = "#"


def to_section_ids(retrieved: Sequence[str]) -> list[str]:
    """Strip chunk suffixes and de-duplicate, preserving rank order."""
    seen: set[str] = set()
    ordered: list[str] = []
    for item in retrieved:
        section_id = item.split(_CHUNK_SEP, 1)[0]
        if section_id not in seen:
            seen.add(section_id)
            ordered.append(section_id)
    return ordered


def _split_section_id(section_id: str) -> tuple[str, str, str, str] | None:
    parts = section_id.split("/", 3)
    if len(parts) != 4:
        return None
    return parts[0], parts[1], parts[2], parts[3]


def relevance_gain(retrieved_section_id: str, target: GroundTruthTarget) -> float:
    """Gain in ``[0, 1]`` for one retrieved section against one target."""
    parts = _split_section_id(retrieved_section_id)
    if parts is None:
        return 0.0
    source, document, version, section = parts
    if (source, document, version) != (target.source, target.document, target.version):
        return 0.0
    if target.section is None:
        return 1.0
    if section == target.section or section.startswith(target.section + "."):
        return 1.0
    if target.section.startswith(section + "."):
        return ANCESTOR_GAIN
    return 0.0


@dataclass(frozen=True)
class PairScore:
    """Per-pair retrieval scores at cutoff ``k``."""

    qa_id: str
    ndcg: float
    recall: float
    reciprocal_rank: float
    forbidden_rate: float | None


def _assign_gains(
    ranked_sections: Sequence[str], targets: Sequence[GroundTruthTarget]
) -> list[float]:
    """Greedy consume-once assignment: each position takes the best unused target."""
    unused = list(range(len(targets)))
    gains: list[float] = []
    for section_id in ranked_sections:
        best_gain = 0.0
        best_index: int | None = None
        for index in unused:
            gain = relevance_gain(section_id, targets[index])
            if gain > best_gain:
                best_gain = gain
                best_index = index
        if best_index is not None:
            unused.remove(best_index)
        gains.append(best_gain)
    return gains


def _dcg(gains: Sequence[float]) -> float:
    return sum(g / math.log2(rank + 1) for rank, g in enumerate(gains, start=1))


def score_pair(pair: BenchmarkQAPair, retrieved: Sequence[str], k: int = 10) -> PairScore:
    """Score one non-negative pair. ``retrieved`` is ranked best-first."""
    if k <= 0:
        raise ValueError(f"k must be positive; got {k}")
    if pair.is_negative:
        raise ValueError(f"{pair.qa_id}: negative pairs have no relevance targets to score")

    ranked = to_section_ids(retrieved)[:k]
    gains = _assign_gains(ranked, pair.targets)

    ideal = _dcg([1.0] * min(len(pair.targets), k))
    ndcg = _dcg(gains) / ideal if ideal > 0 else 0.0
    recall = sum(gains) / len(pair.targets)

    reciprocal_rank = 0.0
    for rank, gain in enumerate(gains, start=1):
        if gain >= 1.0:
            reciprocal_rank = 1.0 / rank
            break

    forbidden_rate: float | None = None
    if pair.forbidden_documents:
        forbidden = set(pair.forbidden_documents)
        hits = sum(1 for s in ranked if "/".join(s.split("/", 2)[:2]) in forbidden)
        forbidden_rate = hits / len(ranked) if ranked else 0.0

    return PairScore(
        qa_id=pair.qa_id,
        ndcg=ndcg,
        recall=recall,
        reciprocal_rank=reciprocal_rank,
        forbidden_rate=forbidden_rate,
    )


@dataclass(frozen=True)
class AggregateScore:
    """Macro-averages over a group of scored pairs."""

    n_pairs: int
    ndcg: float
    recall: float
    mrr: float
    forbidden_rate: float | None


def aggregate(scores: Sequence[PairScore]) -> AggregateScore:
    """Macro-average pair scores; ``forbidden_rate`` averages only pairs that define it."""
    if not scores:
        return AggregateScore(n_pairs=0, ndcg=0.0, recall=0.0, mrr=0.0, forbidden_rate=None)
    n = len(scores)
    forbidden = [s.forbidden_rate for s in scores if s.forbidden_rate is not None]
    return AggregateScore(
        n_pairs=n,
        ndcg=sum(s.ndcg for s in scores) / n,
        recall=sum(s.recall for s in scores) / n,
        mrr=sum(s.reciprocal_rank for s in scores) / n,
        forbidden_rate=sum(forbidden) / len(forbidden) if forbidden else None,
    )
