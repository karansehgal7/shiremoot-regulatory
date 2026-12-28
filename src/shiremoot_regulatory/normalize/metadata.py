"""
metadata.py
===========

R2.5 scope: metadata enrichment layer that adds per-document attributes
downstream (R3 retrieval, R5 GRPO reward) relies on.

Enriched fields (LOCKED in R2.1 design doc):
    jurisdiction : {"uk-pra", "uk-fca", "eu-eba", "uk-boe"}
    doctype      : inferred from document-slug prefix via DOCTYPE_PREFIX_MAP;
                   falls back to "unknown" when no prefix matches
    publication_date : ISO-8601 (YYYY-MM-DD) parsed from the version slug
                       (``v2023-12`` -> ``"2023-12-01"``; ``v2019`` ->
                       ``"2019-01-01"``; invalid -> ``None``)
    internal_references : sorted deduplicated tuple of canonical section-id
                          strings (``source/document/version/section``)
                          detected in the raw markdown body; only references
                          whose source + document slug + version shape are
                          already known to the normalise module are retained,
                          so unknown or hallucinated slugs are silently
                          dropped (no false-positive inflation)

R2.5 ships enrich() under the CI-env preflight discipline — all four gates
(ruff lint, ruff format, mypy strict, pytest) green before packaging.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from shiremoot_regulatory.normalize.section_ids import (
    ALLOWED_SOURCES,
    KNOWN_DOCUMENT_SLUGS,
    VERSION_RE,
    SectionedDocument,
)

JURISDICTION_BY_SOURCE: dict[str, str] = {
    "pra": "uk-pra",
    "fca": "uk-fca",
    "eba": "eu-eba",
    "boe": "uk-boe",
}


DOCTYPE_PREFIX_MAP: dict[str, str] = {
    "ss": "supervisory-statement",
    "cp": "consultation-paper",
    "dp": "discussion-paper",
    "ps": "policy-statement",
    "fg": "finalised-guidance",
    "sop": "statement-of-policy",
    "working-paper": "working-paper",
    "irrbb": "guidelines",
    "prin": "sourcebook",
}


_UNKNOWN_DOCTYPE: str = "unknown"


# Regex matching canonical section-id references inside markdown bodies.
# Shape: <source>/<document>/<version>/<section>
#   - source : one of ALLOWED_SOURCES (narrow)
#   - document : lowercase alphanumeric + hyphen (non-greedy so a trailing
#                version does not get swallowed into the document slug)
#   - version : v<YYYY>(-<MM>)?
#   - section : starts with alnum; permits inner dots (e.g. "B.2.2", "A.1")
#
# A match whose document slug is not in KNOWN_DOCUMENT_SLUGS is dropped at
# the Python level (see _extract_internal_references); keeping the regex
# loose here lets future doc-slug additions flow through without a regex
# edit.
_INTERNAL_REF_RE: re.Pattern[str] = re.compile(
    r"\b(?P<src>pra|fca|eba|boe)"
    r"/(?P<doc>[a-z0-9]+(?:-[a-z0-9]+)*?)"
    r"/(?P<ver>v\d{4}(?:-\d{2})?)"
    r"/(?P<sec>[A-Za-z0-9](?:[A-Za-z0-9.]*[A-Za-z0-9])?)"
)


@dataclass(frozen=True)
class EnrichedMetadata:
    jurisdiction: str
    doctype: str
    publication_date: str | None
    internal_references: tuple[str, ...]


def infer_doctype(document_slug: str) -> str:
    """Infer the doctype from the document slug's prefix.

    Returns the mapped doctype, or ``"unknown"`` if no prefix matches.
    """
    for prefix, dt in DOCTYPE_PREFIX_MAP.items():
        if document_slug.startswith(prefix):
            return dt
    return _UNKNOWN_DOCTYPE


def _parse_version_to_date(version: str) -> str | None:
    """Parse ISO-8601 publication date from a version slug.

    ``v2023-12`` -> ``"2023-12-01"``
    ``v2019``     -> ``"2019-01-01"``
    anything else -> ``None``

    The parser pins day=01 because regulator version slugs carry month
    granularity at best; downstream consumers that need a real calendar day
    must look at the underlying PDF/HTML metadata.
    """
    if not VERSION_RE.match(version):
        return None
    numeric = version[1:]  # strip leading "v"
    if "-" in numeric:
        year_str, month_str = numeric.split("-", 1)
        return f"{year_str}-{month_str}-01"
    return f"{numeric}-01-01"


def _extract_internal_references(markdown_body: str) -> tuple[str, ...]:
    """Extract canonical section-id references from a markdown body.

    Returns a deterministic sorted tuple with duplicates removed. Only
    matches whose source + document slug + version shape are already
    known to the normalise module are retained; unknown document slugs or
    malformed version strings are dropped silently to prevent false
    positives.
    """
    found: set[str] = set()
    for match in _INTERNAL_REF_RE.finditer(markdown_body):
        src = match.group("src")
        doc = match.group("doc")
        ver = match.group("ver")
        sec = match.group("sec")
        if (
            src in ALLOWED_SOURCES
            and doc in KNOWN_DOCUMENT_SLUGS
            and VERSION_RE.match(ver) is not None
        ):
            found.add(f"{src}/{doc}/{ver}/{sec}")
    return tuple(sorted(found))


def enrich(
    sectioned_document: SectionedDocument,
) -> EnrichedMetadata:
    """Attach jurisdiction / doctype / date / references to a sectioned doc.

    Args:
        sectioned_document: output of
            :func:`shiremoot_regulatory.normalize.section_ids.parse`.

    Returns:
        :class:`EnrichedMetadata` to be attached to the R2.5 manifest
        alongside the SectionId -> SHA-256 table.

    Raises:
        ValueError: if ``sectioned_document.source`` is not in
                    :data:`JURISDICTION_BY_SOURCE`. Unknown document slugs
                    are permitted — they emit ``doctype="unknown"`` so that
                    corpus ingestion does not fail on a newly-landed
                    regulator document that has not yet been slug-registered
                    (a design-by-defect decision: R3 should see the
                    document and flag it rather than skip it silently).
    """
    source = sectioned_document.source
    if source not in JURISDICTION_BY_SOURCE:
        raise ValueError(
            f"document source {source!r} not in JURISDICTION_BY_SOURCE: "
            f"{sorted(JURISDICTION_BY_SOURCE)}"
        )

    jurisdiction = JURISDICTION_BY_SOURCE[source]
    doctype = infer_doctype(sectioned_document.document)
    publication_date = _parse_version_to_date(sectioned_document.version)
    internal_references = _extract_internal_references(sectioned_document.raw_markdown)

    return EnrichedMetadata(
        jurisdiction=jurisdiction,
        doctype=doctype,
        publication_date=publication_date,
        internal_references=internal_references,
    )
