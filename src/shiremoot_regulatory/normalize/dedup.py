"""
dedup.py
========

R2.4 scope: near-duplicate detection via MinHash + LSH, within-source vs
cross-source thresholds.

Approach (LOCKED in R2.1 design doc):
    - 5-gram word shingles (whitespace-split, lowercase, punctuation stripped)
    - 128 MinHash permutations (datasketch default; good precision at ~2% error)
    - LSH index with Jaccard threshold **0.85 for same-source** and
      **0.95 for cross-source** — regulators often quote each other verbatim
      (e.g. EBA guidelines citing PRA SS1/23), and those citations are
      *not* duplicates for retrieval purposes.

TODO(R2.4): implement + unit test with synthetic near-dup fixtures.
"""

from __future__ import annotations

from dataclasses import dataclass


SHINGLE_SIZE: int = 5
NUM_PERMUTATIONS: int = 128
SAME_SOURCE_JACCARD_THRESHOLD: float = 0.85
CROSS_SOURCE_JACCARD_THRESHOLD: float = 0.95


@dataclass(frozen=True)
class DedupCluster:
    """A cluster of near-duplicate sections flagged by the LSH index."""

    representative_section_id: str          # e.g. "pra/ss1-23/v2023-05/2.4"
    member_section_ids: tuple[str, ...]     # includes the representative
    jaccard_estimate: float                 # min pairwise within the cluster


def near_dup_clusters(
    sectioned_documents: list,  # list[SectionedDocument] — typed loosely to avoid circular import
) -> list[DedupCluster]:
    """Flag near-duplicate sections across the corpus.

    Args:
        sectioned_documents: output of :func:`normalize.section_ids.parse` on
                             every doc in a corpus-YYYY-MM/ drop.

    Returns:
        A list of :class:`DedupCluster` for every non-trivial cluster
        (|members| ≥ 2). Singleton sections are not returned.
    """
    # TODO(R2.4): MinHash each section_body with 128 perms
    # TODO(R2.4): LSH index per-source + cross-source with the two thresholds
    # TODO(R2.4): walk connected components to form clusters
    # TODO(R2.4): pick the earliest (by version) section as representative
    raise NotImplementedError("near_dup_clusters lands in R2.4 (PR #21)")
