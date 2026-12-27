"""
metadata.py
===========

R2.4 scope: metadata enrichment layer that adds per-document attributes
downstream (R3 retrieval, R5 GRPO reward) relies on.

Enriched fields (LOCKED in R2.1 design doc):
    jurisdiction : {"uk-pra", "uk-fca", "eu-eba", "uk-boe"}  — explicit
    doctype      : {"ss", "cp", "dp", "ps", "fg", "sop", "working-paper",
                    "report", "guidelines", "rulebook"}      — explicit
    date         : ISO-8601 publication date (YYYY-MM-DD)    — from PDF metadata
                                                                or HTML <meta>
    references   : list[SectionId]                            — internal cross-refs
                                                                detected via regex
                                                                over section bodies

TODO(R2.4): implement enrich() + fixtures.
"""

from __future__ import annotations

from dataclasses import dataclass


JURISDICTION_BY_SOURCE: dict[str, str] = {
    "pra": "uk-pra",
    "fca": "uk-fca",
    "eba": "eu-eba",
    "boe": "uk-boe",
}


# Doc-slug prefix → doctype. Used by :func:`infer_doctype` as a fallback when
# the PDF/HTML metadata does not declare a doctype.
DOCTYPE_PREFIX_MAP: dict[str, str] = {
    "ss":            "supervisory-statement",
    "cp":            "consultation-paper",
    "dp":            "discussion-paper",
    "ps":            "policy-statement",
    "fg":            "finalised-guidance",
    "sop":           "statement-of-policy",
    "working-paper": "working-paper",
    "irrbb":         "guidelines",
}


@dataclass(frozen=True)
class EnrichedMetadata:
    jurisdiction: str
    doctype: str
    publication_date: str | None   # ISO-8601 or None if unrecoverable
    internal_references: tuple[str, ...]  # SectionId strings this doc cites


def infer_doctype(document_slug: str) -> str:
    """Infer the doctype from the document slug's prefix.

    Returns the mapped doctype, or ``"unknown"`` if no prefix matches. R2.4
    implementation will combine this with PDF/HTML metadata extraction.
    """
    for prefix, dt in DOCTYPE_PREFIX_MAP.items():
        if document_slug.startswith(prefix):
            return dt
    return "unknown"


def enrich(
    sectioned_document,   # SectionedDocument — loose typing to avoid circular import
) -> EnrichedMetadata:
    """Attach jurisdiction / doctype / date / references to a sectioned doc.

    Args:
        sectioned_document: output of :mod:`section_ids.parse`.

    Returns:
        :class:`EnrichedMetadata` to be attached to the R2.5 manifest alongside
        the SectionId → SHA-256 table.
    """
    # TODO(R2.4): PDF metadata / HTML <meta> date extraction
    # TODO(R2.4): internal-reference regex over section bodies (e.g. "SS1/23 §2.4")
    # TODO(R2.4): FG-number refusal (never emit a reference that would collide
    #             FG23/5 with FG22/5 — mirror the section_ids guardrail)
    raise NotImplementedError("enrich() lands in R2.4 (PR #21)")
