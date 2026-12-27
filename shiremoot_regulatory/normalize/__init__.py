"""
shiremoot_regulatory.normalize
==============================

R2 corpus-normalisation submodule for Shiremoot Regulatory.

Transforms raw regulator-site artefacts (PDF + HTML) harvested by R1 into
section-indexed Markdown ready for R3 dense-RAG baseline ingestion.

Pipeline (end-to-end, R2.5):
    raw_bytes  --(pdf_to_md | html_to_md)-->  markdown
    markdown   --(section_ids.extract)-->      SectionedDocument
    documents  --(dedup.near_dup_clusters)-->  deduped set
    documents  --(metadata.enrich)-->          enriched set
    enriched   --(manifest.write)-->           corpus-YYYY-MM/manifest.json

Section-ID schema (LOCKED 26 Dec 2026, see docs/r2_normalize_design.md):
    source / document / version / section
    e.g. ``fca/fg23-5/v2023-12/B.2.2``

Critical identity invariant (FG23/5 ≠ FG22/5):
    section_ids.parse() MUST refuse to collapse FG23/5 (SYSC 19D remuneration)
    with FG22/5 (Consumer Duty). Tested by test_normalize.test_section_ids
    .test_fg235_never_collides_with_fg225.

R2.1 scaffold state: all modules expose their public API with TODO(R2.N)
markers; implementations land in R2.2 through R2.5.
"""

from __future__ import annotations

__all__ = [
    "pdf_to_md",
    "html_to_md",
    "section_ids",
    "dedup",
    "metadata",
    "SectionedDocument",
    "SectionId",
]

# Re-export the two frozen dataclasses so downstream (R3 retrieval) can import
# them without touching the submodule internals.
from shiremoot_regulatory.normalize.section_ids import (  # noqa: E402
    SectionedDocument,
    SectionId,
)
