"""R2.4 MinHash + LSH smoke-test placeholders. All xfail until R2.4 ships."""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.dedup import (
    CROSS_SOURCE_JACCARD_THRESHOLD,
    SAME_SOURCE_JACCARD_THRESHOLD,
    SHINGLE_SIZE,
    near_dup_clusters,
)


def test_thresholds_match_design_doc() -> None:
    """Scaffold-level invariants pinned so a casual edit cannot silently
    change the dedup contract."""
    assert SHINGLE_SIZE == 5
    assert SAME_SOURCE_JACCARD_THRESHOLD == 0.85
    assert CROSS_SOURCE_JACCARD_THRESHOLD == 0.95
    # Cross-source threshold must be stricter than same-source (regulators
    # legitimately quote each other verbatim — that's citation, not dup).
    assert CROSS_SOURCE_JACCARD_THRESHOLD > SAME_SOURCE_JACCARD_THRESHOLD


@pytest.mark.xfail(reason="near_dup_clusters lands in R2.4 (PR #21)", strict=True)
def test_near_dup_clusters_api_shape() -> None:
    clusters = near_dup_clusters([])
    assert clusters == []
