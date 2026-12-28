"""
section_ids.py
==============

Section-ID extraction + schema enforcement.

SCHEMA (LOCKED 26 Dec 2026 via R2.1 design doc):

    <source>/<document>/<version>/<section>

    source   : {"pra", "fca", "eba", "boe"}           — regulator jurisdiction slug
    document : <doc-slug>                              — e.g. "ss1-23", "fg23-5",
                                                         "irrbb-csrbb", "financial-stability-report"
    version  : v<YYYY>-<MM>                            — publication-date version string
                                                         (e.g. "v2023-12" for FG23/5
                                                         published 5 December 2023)
    section  : hierarchical dot notation               — Part/chapter/paragraph
                                                         (e.g. "A.1", "A.1.2", "B.2.2.a")

Example canonical section IDs this module must produce:

    fca/fg23-5/v2023-12/A.1          (FG23/5 Part A §1 — "Introduction")
    fca/fg23-5/v2023-12/B.2.2        (FG23/5 Part B §2.2 — "Proportionality levels")
    fca/fg23-5/v2023-12/D.4.1        (FG23/5 Part D ¶4.1 — "Guidance to firms in levels")
    pra/ss1-23/v2023-05/P1.2         (SS1/23 Principle 1.2 — "Model inventory")
    eba/irrbb-csrbb/v2022/5.1        (EBA IRRBB Chapter 5 §1)
    boe/financial-stability-report/v2024-06/foreword

CRITICAL IDENTITY INVARIANT (R2.3 implementation, R2.1 test pin):

    FG23/5 (SYSC 19D remuneration proportionality, Dec 2023)
        MUST NOT collide with
    FG22/5 (Consumer Duty, Jul 2022)

    Both are ``fca/<document>/<version>/<section>`` but with different
    ``document`` and ``version`` slugs. The parser must refuse to issue a
    SectionId whose document slug normalises to one FG number while the source
    text references the other. See the test file for the enforcement contract.

TODO(R2.3): implement parse() + per-source section-header grammars.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# ---------------------------------------------------------------------------
# Frozen dataclasses (API surface for R3 dense-RAG)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SectionId:
    """A canonical, serialisable section identifier.

    The ``__str__`` form is the URL-safe path ``source/document/version/section``
    that the R2.5 manifest records as the primary key and the R5 GRPO reward
    verifier scores against.
    """

    source: str  # one of {"pra", "fca", "eba", "boe"}
    document: str  # doc-slug, e.g. "fg23-5", "ss1-23"
    version: str  # "v<YYYY>-<MM>" or "v<YYYY>"
    section: str  # dot-notation hierarchical path, e.g. "B.2.2"

    def __str__(self) -> str:  # noqa: D401 — standard dunder
        return f"{self.source}/{self.document}/{self.version}/{self.section}"


@dataclass(frozen=True)
class SectionedDocument:
    """A parsed document, section-indexed ready for retrieval."""

    source: str
    document: str
    version: str
    sections: dict[str, str]  # section_path (dot notation) -> section markdown body
    raw_markdown: str
    sha256: str  # over raw_markdown bytes (for R2.5 manifest)


# ---------------------------------------------------------------------------
# Section-ID schema (compile-time constants)
# ---------------------------------------------------------------------------

ALLOWED_SOURCES: frozenset[str] = frozenset({"pra", "fca", "eba", "boe"})

# Document-slug patterns known to the system. Used by parse() to validate the
# document part of a SectionId and to refuse FG23/5 vs FG22/5 collision.
KNOWN_DOCUMENT_SLUGS: frozenset[str] = frozenset(
    {
        # PRA
        "ss1-23",
        "ss2-19",
        # FCA — the two below MUST remain distinct (see module docstring).
        "fg23-5",  # General Guidance on Proportionality — SYSC 19D remuneration (5 Dec 2023)
        "fg22-5",  # Consumer Duty (Jul 2022)
        "prin",  # FCA Handbook Principles for Businesses sourcebook (incl. PRIN 2A Consumer Duty)
        # EBA
        "irrbb-csrbb",
        # BoE
        "financial-stability-report",
        "monetary-policy-report",
        "working-papers",
    }
)


# Regex for the version-string component. Accepts "v2023-12" (month-granular)
# and "v2023" (year-granular) so pre-2020 archive docs without a published
# month can still carry a version slug.
VERSION_RE: re.Pattern[str] = re.compile(r"^v\d{4}(-\d{2})?$")


def validate_schema(sid: SectionId) -> None:
    """Raise :class:`ValueError` if ``sid`` violates the locked schema.

    Called by :func:`parse` at the end of extraction; also exposed publicly so
    R3 can validate SectionIds reconstructed from the manifest.
    """
    if sid.source not in ALLOWED_SOURCES:
        raise ValueError(f"section-id source {sid.source!r} not in {sorted(ALLOWED_SOURCES)}")
    if sid.document not in KNOWN_DOCUMENT_SLUGS:
        raise ValueError(
            f"section-id document slug {sid.document!r} not in KNOWN_DOCUMENT_SLUGS; "
            "add it to the frozenset in section_ids.py and document it in "
            "docs/r2_normalize_design.md before use"
        )
    if not VERSION_RE.match(sid.version):
        raise ValueError(f"section-id version {sid.version!r} does not match v<YYYY>(-<MM>)?")
    if not sid.section or not sid.section[0].isalnum():
        raise ValueError(
            f"section-id section {sid.section!r} must start with alnum (e.g. 'A.1', '2.4')"
        )


def parse(
    markdown: str,
    source: str,
    document: str,
    version: str,
) -> SectionedDocument:
    """Extract section headings from ``markdown`` and index each section.

    TODO(R2.3): per-source grammars — FG-style ``Part A`` / ``Part B``, SS-style
    numbered ``1.`` / ``1.1``, EBA-style chapter + article numbering, BoE WP-
    style ``Section N`` or ``Chapter N``.

    Args:
        markdown: Markdown body produced by :mod:`pdf_to_md` or :mod:`html_to_md`.
        source:   Regulator slug, must be in :data:`ALLOWED_SOURCES`.
        document: Doc slug, must be in :data:`KNOWN_DOCUMENT_SLUGS`.
        version:  Version slug, must match :data:`VERSION_RE`.

    Returns:
        :class:`SectionedDocument` with every leaf section keyed by its dot-notation
        path (e.g. ``"B.2.2"``). Caller composes the full SectionId by prefixing
        ``source/document/version/``.

    Raises:
        ValueError: if any of ``source``, ``document``, ``version`` is invalid, or
                    if a parsed section header would collide across documents.
    """
    # TODO(R2.3): per-source heading-pattern dispatchers
    # TODO(R2.3): FG23/5 vs FG22/5 collision refusal (raises ValueError with
    #             diagnostic naming both candidate slugs)
    raise NotImplementedError("parse() lands in R2.3 (PR #20)")
