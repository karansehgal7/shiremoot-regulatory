"""R2.4 MinHash + LSH tests — flips api_shape xfail + adds algorithmic coverage.

Covers:
    - Scaffold-level invariants (constants match design doc)
    - API shape (empty input returns empty list) — flipped from R2.1 xfail-strict
    - Single-section corpus returns no clusters (singletons excluded)
    - Identical sections cluster together (trivially)
    - Distinct sections do NOT cluster (negative control)
    - Near-duplicate detection (same source, paraphrase stays under threshold)
    - Cross-source stricter threshold (regulators quoting each other verbatim
      does NOT get flagged as a duplicate at the cross-source bar)
    - Representative is earliest version within a cluster
    - Deterministic output ordering (lexicographic on representative_section_id)
"""

from __future__ import annotations

from shiremoot_regulatory.normalize.dedup import (
    CROSS_SOURCE_JACCARD_THRESHOLD,
    SAME_SOURCE_JACCARD_THRESHOLD,
    SHINGLE_SIZE,
    DedupCluster,
    near_dup_clusters,
)
from shiremoot_regulatory.normalize.section_ids import SectionedDocument


def _make_doc(
    source: str,
    document: str,
    version: str,
    sections: dict[str, str],
) -> SectionedDocument:
    """Build a SectionedDocument for tests without needing parse() implemented."""
    raw_markdown = "\n\n".join(sections.values())
    # sha256 is only used by R2.5 manifest; any non-empty string is fine for tests.
    return SectionedDocument(
        source=source,
        document=document,
        version=version,
        sections=sections,
        raw_markdown=raw_markdown,
        sha256="test-sha-placeholder",
    )


# ---------------------------------------------------------------------------
# Scaffold-level invariants (preserved from R2.1)
# ---------------------------------------------------------------------------


def test_thresholds_match_design_doc() -> None:
    """Scaffold invariants pinned so a casual edit cannot silently
    change the dedup contract."""
    assert SHINGLE_SIZE == 5
    assert SAME_SOURCE_JACCARD_THRESHOLD == 0.85
    assert CROSS_SOURCE_JACCARD_THRESHOLD == 0.95
    # Cross-source threshold must be stricter than same-source (regulators
    # legitimately quote each other verbatim - that's citation, not dup).
    assert CROSS_SOURCE_JACCARD_THRESHOLD > SAME_SOURCE_JACCARD_THRESHOLD


# ---------------------------------------------------------------------------
# API-shape layer (flipped from R2.1 xfail-strict)
# ---------------------------------------------------------------------------


def test_near_dup_clusters_api_shape() -> None:
    """Empty input returns an empty list (no clusters).

    Flipped from R2.1 xfail-strict: implementation now lands in R2.4.
    """
    clusters = near_dup_clusters([])
    assert clusters == []


def test_near_dup_clusters_singleton_section_returns_no_clusters() -> None:
    """A corpus with one single section cannot form a cluster.

    Clusters require |members| >= 2 by construction.
    """
    doc = _make_doc(
        "pra",
        "ss1-23",
        "v2023-05",
        {"1.1": "Model risk management is a key prudential concern."},
    )
    assert near_dup_clusters([doc]) == []


# ---------------------------------------------------------------------------
# Algorithmic layer
# ---------------------------------------------------------------------------


def test_identical_sections_cluster_together() -> None:
    """Two sections with identical bodies form a cluster.

    This exercises the LSH + union-find path end-to-end with a trivial
    positive case.
    """
    body = (
        "The prudential regulation authority expects firms to maintain robust "
        "model risk management frameworks covering development validation and "
        "ongoing monitoring of all material models used in decision making."
    )
    doc_a = _make_doc("pra", "ss1-23", "v2023-05", {"2.1": body})
    doc_b = _make_doc("pra", "ss1-23", "v2024-06", {"2.1": body})

    clusters = near_dup_clusters([doc_a, doc_b])

    assert len(clusters) == 1
    cluster = clusters[0]
    assert isinstance(cluster, DedupCluster)
    assert len(cluster.member_section_ids) == 2
    # Earliest version wins for representative.
    assert cluster.representative_section_id == "pra/ss1-23/v2023-05/2.1"
    assert "pra/ss1-23/v2024-06/2.1" in cluster.member_section_ids
    # Identical bodies should give a Jaccard estimate at the top of the range.
    assert cluster.jaccard_estimate >= 0.95


def test_distinct_sections_do_not_cluster() -> None:
    """Two sections with totally different bodies do not form a cluster."""
    doc_a = _make_doc(
        "pra",
        "ss1-23",
        "v2023-05",
        {
            "1.1": (
                "Model risk management covers the end-to-end lifecycle of models from "
                "development through validation to retirement across all business units."
            )
        },
    )
    doc_b = _make_doc(
        "fca",
        "fg23-5",
        "v2023-12",
        {
            "A.1": (
                "Dual-regulated firms must apply the remuneration code with full "
                "proportionality adjustments calibrated to their size and complexity."
            )
        },
    )
    assert near_dup_clusters([doc_a, doc_b]) == []


def test_near_duplicate_same_source_detected() -> None:
    """A paraphrase within the same regulator source should cluster
    at the 0.85 same-source threshold.

    Construction: ~100-token base + 1-word substitution at mid-position
    gives Jaccard = (N-9) / (N+1) with N = shingle count ~= 96,
    landing at Jaccard ~= 0.91 — above the 0.85 same-source threshold.
    """
    base = (
        "The prudential regulation authority expects firms to maintain comprehensive "
        "model risk management frameworks covering the full lifecycle of all material "
        "models used in internal decision making and external regulatory reporting. "
        "These frameworks shall address model development model validation ongoing "
        "monitoring model performance tracking and timely remediation of any identified "
        "weaknesses or deficiencies across every business line. The governance "
        "arrangements must assign clear named senior management accountability provide "
        "for independent challenge and establish escalation routes to the firm's board "
        "or relevant risk committee for any material model risk concerns that cannot "
        "be resolved at management level."
    )
    # Near-duplicate: swap "comprehensive" -> "detailed" (1-word substitution)
    near_dup = base.replace("comprehensive", "detailed", 1)
    doc_a = _make_doc("pra", "ss1-23", "v2023-05", {"2.1": base})
    doc_b = _make_doc("pra", "ss1-23", "v2024-06", {"2.1": near_dup})

    clusters = near_dup_clusters([doc_a, doc_b])

    assert len(clusters) == 1
    assert clusters[0].representative_section_id == "pra/ss1-23/v2023-05/2.1"


def test_cross_source_stricter_than_same_source() -> None:
    """A near-duplicate across different sources does NOT cluster at the
    0.95 cross-source threshold when a same-source pair would.

    The whole point of the two-threshold design: EBA guidelines quoting
    PRA SS text verbatim is a citation, not a duplicate. Jaccard must
    fall between the two thresholds for the test to meaningfully exercise
    this — same ~100-token base + 1-word swap gives Jaccard ~= 0.91
    (above 0.85 same-source bar, below 0.95 cross-source bar).
    """
    base = (
        "The prudential regulation authority expects firms to maintain comprehensive "
        "model risk management frameworks covering the full lifecycle of all material "
        "models used in internal decision making and external regulatory reporting. "
        "These frameworks shall address model development model validation ongoing "
        "monitoring model performance tracking and timely remediation of any identified "
        "weaknesses or deficiencies across every business line. The governance "
        "arrangements must assign clear named senior management accountability provide "
        "for independent challenge and establish escalation routes to the firm's board "
        "or relevant risk committee for any material model risk concerns that cannot "
        "be resolved at management level."
    )
    near_dup = base.replace("comprehensive", "detailed", 1)

    doc_pra = _make_doc("pra", "ss1-23", "v2023-05", {"2.1": base})
    doc_eba = _make_doc("eba", "irrbb-csrbb", "v2022", {"5.1": near_dup})

    clusters = near_dup_clusters([doc_pra, doc_eba])

    # Cross-source bar is 0.95; Jaccard ~0.91 sits below it, so no cluster
    # forms across the two different regulators.
    assert clusters == []


def test_cross_source_verbatim_duplicate_does_cluster() -> None:
    """A fully verbatim cross-source copy (Jaccard ~= 1.0) WILL exceed
    even the 0.95 cross-source threshold and form a cluster.

    This is the edge case: EBA republishing a PRA passage word-for-word
    does flag as a dup, which is the correct behaviour for retrieval
    dedup (we don't want both copies ranking for the same query).
    """
    body = (
        "The governance framework for model risk management requires named senior "
        "manager accountability clear escalation channels independent validation "
        "functions and robust tiering of models by materiality risk and regulatory "
        "scope with tier-specific controls applied proportionally to each tier."
    )
    doc_pra = _make_doc("pra", "ss1-23", "v2023-05", {"3.1": body})
    doc_eba = _make_doc("eba", "irrbb-csrbb", "v2022", {"2.4": body})

    clusters = near_dup_clusters([doc_pra, doc_eba])

    assert len(clusters) == 1
    # PRA 2023 is earlier than EBA 2022? No — 2022 < 2023.
    # Earliest-by-version representative should be the EBA 2022 one.
    assert clusters[0].representative_section_id == "eba/irrbb-csrbb/v2022/2.4"


def test_output_is_deterministic_lexicographic() -> None:
    """Multiple clusters are returned sorted by representative_section_id,
    so repeated runs produce identical output for the same input."""
    # Two disjoint cluster pairs.
    body_a = (
        "Alpha beta gamma delta epsilon zeta eta theta iota kappa lambda mu nu xi "
        "omicron pi rho sigma tau upsilon phi chi psi omega alpha beta gamma delta."
    )
    body_b = (
        "Lorem ipsum dolor sit amet consectetur adipiscing elit sed do eiusmod "
        "tempor incididunt ut labore et dolore magna aliqua ut enim ad minim veniam."
    )
    docs = [
        _make_doc("pra", "ss2-19", "v2023-05", {"1.1": body_a}),
        _make_doc("pra", "ss2-19", "v2024-06", {"1.1": body_a}),
        _make_doc("fca", "fg23-5", "v2023-12", {"A.1": body_b}),
        _make_doc("fca", "fg23-5", "v2024-01", {"A.1": body_b}),
    ]

    clusters_a = near_dup_clusters(docs)
    clusters_b = near_dup_clusters(docs)
    assert clusters_a == clusters_b
    # Lexicographic: fca comes before pra
    assert clusters_a[0].representative_section_id.startswith("fca/")
    assert clusters_a[1].representative_section_id.startswith("pra/")


def test_member_section_ids_includes_representative() -> None:
    """The representative is always a member of its own cluster."""
    body = (
        "The regulator expects firms to adopt risk-based tiering of their models "
        "with critical material moderate and immaterial categories each carrying "
        "distinct governance validation and monitoring requirements across the firm."
    )
    docs = [
        _make_doc("pra", "ss1-23", "v2023-05", {"2.1": body}),
        _make_doc("pra", "ss1-23", "v2024-06", {"2.1": body}),
    ]
    clusters = near_dup_clusters(docs)
    assert len(clusters) == 1
    assert clusters[0].representative_section_id in clusters[0].member_section_ids
