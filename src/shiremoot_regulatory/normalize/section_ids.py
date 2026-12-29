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

CRITICAL IDENTITY INVARIANT (R2.3 test pin, R2.6 implementation):

    FG23/5 (SYSC 19D remuneration proportionality, Dec 2023)
        MUST NOT collide with
    FG22/5 (Consumer Duty, Jul 2022)

    Both are ``fca/<document>/<version>/<section>`` but with different
    ``document`` and ``version`` slugs. ``parse()`` refuses to issue a
    SectionedDocument whose document slug claims one FG number while the
    source text references the other. The detection uses document-identity
    signal patterns defined in :data:`_DOCUMENT_SIGNALS`.

R2.6 implements the per-source heading grammars + collision detector that the
R2.1 design-doc successor chain promised (originally planned as part of R2.3
but silently descoped during slice-scope tightening — documented in
/areas/shiremoot-regulatory.md R4 findings block).

Per-source section-path convention (also pinned in docs/r4_benchmark_design.md §4):

* PRA SS1/23 — chapter paragraphs ``"1.2"``; principles ``"P1"``, sub-principles
  ``"P1.3"``, lettered items ``"P1.3.c"``. The ``P`` prefix is load-bearing:
  Introduction ¶1.2 (scope) and Principle 1.2 (model inventory) would otherwise
  share the id ``1.2``.
* FCA FG23/5 — Part letter + paragraph (``"B"``, ``"A.1.1"``, ``"C.3.4"``).
* FCA FG22/5 — chapter ``"7"`` or chapter.paragraph ``"4.13"``.
* FCA PRIN — Handbook section ``"2.1"`` / provision ``"2.1.1"``;
  Consumer Duty chapter ``"2A.1"``. Rule-type suffix letters (G/R/E/UK) stripped.
* BoE MPR — ``"MPS"`` (Monetary Policy Summary) or numeric chapter ``"1"``.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

# ---------------------------------------------------------------------------
# Frozen dataclasses (API surface for R3 dense-RAG)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SectionId:
    """A canonical, serialisable section identifier.

    The ``__str__`` form is the URL-safe path ``source/document/version/section``
    that the R2.7 manifest records as the primary key and the R5 GRPO reward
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
    sha256: str  # over raw_markdown bytes (for R2.7 manifest)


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
        "ss2-21",  # Added in R1 touch extended (29 Dec 2026) -- Outsourcing + TPR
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


# ---------------------------------------------------------------------------
# Document-identity collision detection (R2.6)
# ---------------------------------------------------------------------------
#
# FG23/5 vs FG22/5 share the ``fca/<doc>/<ver>/<sec>`` prefix shape but address
# wholly different regulatory domains. If markdown body text claims document X
# but strongly matches document Y's identity signals and shows no signals for
# the claimed document, ``parse()`` refuses with a ValueError that names both
# candidates.
#
# Scope is deliberately narrow — only the fg23-5 ↔ fg22-5 pair, which is the
# documented collision risk. PRIN legitimately references "Consumer Duty" in
# its own PRIN 2A chapter so it is NOT a confusable sibling. New confusable
# pairs can be added to ``_CONFUSABLE_PAIRS`` without touching the detector.

_DOCUMENT_SIGNALS: dict[str, tuple[re.Pattern[str], ...]] = {
    "fg22-5": (
        re.compile(r"\bconsumer\s+duty\b", re.IGNORECASE),
        re.compile(r"\bprinciple\s+12\b", re.IGNORECASE),
        re.compile(r"\bPRIN\s+2A\b", re.IGNORECASE),
        re.compile(r"\bcross-cutting\s+rules\b", re.IGNORECASE),
        re.compile(r"\bgood\s+outcomes\s+for\s+retail\s+customers\b", re.IGNORECASE),
    ),
    "fg23-5": (
        re.compile(r"\bSYSC\s+19D\b", re.IGNORECASE),
        re.compile(r"\bremuneration\s+code\b", re.IGNORECASE),
        re.compile(r"\bproportionality\s+level\b", re.IGNORECASE),
        re.compile(r"\bdual-regulated\s+firms?\b", re.IGNORECASE),
        re.compile(r"\bmaterial\s+risk\s+takers?\b", re.IGNORECASE),
    ),
}

_CONFUSABLE_PAIRS: dict[str, str] = {
    "fg23-5": "fg22-5",
    "fg22-5": "fg23-5",
}


def _count_signals(markdown: str, document: str) -> int:
    patterns = _DOCUMENT_SIGNALS.get(document, ())
    return sum(1 for p in patterns if p.search(markdown))


def _detect_collision(markdown: str, claimed_document: str) -> None:
    """Raise ValueError if markdown signals a confusable sibling, not the claim."""
    other = _CONFUSABLE_PAIRS.get(claimed_document)
    if other is None:
        return
    claimed_hits = _count_signals(markdown, claimed_document)
    other_hits = _count_signals(markdown, other)
    if other_hits >= 1 and claimed_hits == 0:
        raise ValueError(
            f"document identity collision: markdown body matches {other!r} signals "
            f"({other_hits} hit(s)) but claimed document is {claimed_document!r}. "
            f"Common cause: an ingestion bug routed {other!r} content under "
            f"{claimed_document!r}. If this really is {claimed_document!r}, the "
            f"markdown should carry at least one identifier that evidences it."
        )


# ---------------------------------------------------------------------------
# Per-source heading grammars (R2.6)
# ---------------------------------------------------------------------------

_HEADING_RE: re.Pattern[str] = re.compile(r"^(#{1,6})\s+(.*?)\s*$", re.MULTILINE)

# A grammar is a callable `(level, text, state) -> section_id | None`. Returning
# None skips the heading (e.g. a `# Part A: ...` heading in FG-style markdown
# updates state but is not itself a leaf section).
Grammar = Callable[[int, str, dict[str, Any]], str | None]


def _split_sections(markdown: str, grammar: Grammar) -> dict[str, str]:
    """Walk markdown headings top-to-bottom; emit ``{section_id: body_text}``.

    Sections are indexed by the id the grammar returns for their heading. The
    body spans from the heading to the next heading (or end-of-document).
    A grammar that returns a duplicate id overwrites the earlier body — the
    convention is that headings produce unique ids within a well-formed source.
    """
    sections: dict[str, str] = {}
    state: dict[str, Any] = {}
    headings = list(_HEADING_RE.finditer(markdown))
    for i, match in enumerate(headings):
        level = len(match.group(1))
        text = match.group(2).strip()
        section_id = grammar(level, text, state)
        if section_id is None:
            continue
        body_start = match.end()
        body_end = headings[i + 1].start() if i + 1 < len(headings) else len(markdown)
        sections[section_id] = markdown[body_start:body_end].strip()
    return sections


_PART_RE: re.Pattern[str] = re.compile(r"^Part\s+([A-Z])\b", re.IGNORECASE)
_NUMERIC_PATH_RE: re.Pattern[str] = re.compile(r"^([0-9]+(?:\.[0-9A-Za-z]+)*)\b")
_PRINCIPLE_RE: re.Pattern[str] = re.compile(r"^Principle\s+([0-9]+)\b", re.IGNORECASE)
_PRINCIPLE_P_RE: re.Pattern[str] = re.compile(r"^P([0-9]+(?:\.[0-9A-Za-z]+)*)\b")
_PRIN_RE: re.Pattern[str] = re.compile(r"^((?:[0-9]+[A-Z]?)(?:\.[0-9A-Za-z]+)*)\b")
_WORD_ID_RE: re.Pattern[str] = re.compile(r"^([a-z][a-z0-9_-]{2,})\b", re.IGNORECASE)
_MPS_RE: re.Pattern[str] = re.compile(r"^Monetary\s+Policy\s+Summary\b", re.IGNORECASE)


def _fca_fg_grammar(level: int, text: str, state: dict[str, Any]) -> str | None:
    """FG-finalised-guidance style: ``# Part A: ...`` + nested numeric headings.

    The current Part letter is sticky — it applies to every numeric heading
    until the next Part heading. A numeric heading encountered before any Part
    heading is emitted without a Part prefix (chapter.paragraph style, useful
    for FG22/5 where Parts are not used).
    """
    part_match = _PART_RE.match(text)
    if part_match:
        state["part"] = part_match.group(1).upper()
        return None
    num_match = _NUMERIC_PATH_RE.match(text)
    if num_match:
        local_path = num_match.group(1)
        part = state.get("part")
        return f"{part}.{local_path}" if part else local_path
    return None


def _fca_prin_grammar(level: int, text: str, state: dict[str, Any]) -> str | None:
    """PRIN sourcebook: ``2.1`` / ``2A.1`` / ``2A.1.17`` with trailing G/R/E stripped.

    The FCA Handbook tags each provision with a rule-type suffix letter —
    G (Guidance), R (Rule), E (Evidential), UK (retained UK law). The
    canonical section id drops that suffix so a question about "PRIN 2A.1.17G"
    and a chunk indexed as "2A.1.17" match.
    """
    match = _PRIN_RE.match(text)
    if not match:
        return None
    raw = match.group(1)
    parts = raw.split(".")
    tail_match = re.fullmatch(r"([0-9]+)([GREH]|UK)?", parts[-1])
    if tail_match and tail_match.group(2):
        parts[-1] = tail_match.group(1)
    return ".".join(parts)


def _pra_ss_grammar(level: int, text: str, state: dict[str, Any]) -> str | None:
    """SS-style: numeric paragraphs, with ``P`` prefix inside the principles zone.

    A ``Principle N`` heading flips ``state["in_principles"]`` on and emits
    ``P{N}`` for the principle heading itself. Subsequent numeric headings
    inherit the P-prefix. An explicit ``P1.3`` heading (useful when HTML→MD
    already renders it so) is also accepted and flips the state.

    A chapter heading like ``1 Introduction`` BEFORE any Principle heading
    emits plain ``1`` / ``1.2``. This is what distinguishes SS1/23's
    Introduction ¶1.2 (scope) from Principle 1.2 (model inventory).
    """
    principle_match = _PRINCIPLE_RE.match(text)
    if principle_match:
        state["in_principles"] = True
        state["principle"] = principle_match.group(1)
        return f"P{principle_match.group(1)}"
    pstyle_match = _PRINCIPLE_P_RE.match(text)
    if pstyle_match:
        state["in_principles"] = True
        return f"P{pstyle_match.group(1)}"
    num_match = _NUMERIC_PATH_RE.match(text)
    if num_match:
        local_path = num_match.group(1)
        return f"P{local_path}" if state.get("in_principles") else local_path
    return None


def _boe_mpr_grammar(level: int, text: str, state: dict[str, Any]) -> str | None:
    """BoE MPR grammar: ``Monetary Policy Summary`` → ``MPS``; numeric chapters."""
    if _MPS_RE.match(text):
        return "MPS"
    num_match = _NUMERIC_PATH_RE.match(text)
    if num_match:
        return num_match.group(1)
    return None


def _generic_grammar(level: int, text: str, state: dict[str, Any]) -> str | None:
    """Fallback: any leading numeric path, or a lowercase keyword section id.

    Keyword section ids (``foreword``, ``abstract``, ``executive-summary``)
    are what BoE FSR and working-paper abstracts need; they are permitted by
    the schema validator (section must start alnum).
    """
    num_match = _NUMERIC_PATH_RE.match(text)
    if num_match:
        return num_match.group(1)
    word_match = _WORD_ID_RE.match(text)
    if word_match:
        return word_match.group(1).lower()
    return None


_GRAMMARS: dict[tuple[str, str], Grammar] = {
    ("fca", "fg23-5"): _fca_fg_grammar,
    ("fca", "fg22-5"): _fca_fg_grammar,
    ("fca", "prin"): _fca_prin_grammar,
    ("pra", "ss1-23"): _pra_ss_grammar,
    ("pra", "ss2-19"): _generic_grammar,
    ("pra", "ss2-21"): _generic_grammar,
    ("boe", "monetary-policy-report"): _boe_mpr_grammar,
    ("boe", "financial-stability-report"): _generic_grammar,
    ("boe", "working-papers"): _generic_grammar,
    ("eba", "irrbb-csrbb"): _generic_grammar,
}


def _grammar_for(source: str, document: str) -> Grammar:
    return _GRAMMARS.get((source, document), _generic_grammar)


# ---------------------------------------------------------------------------
# parse() — public entry point (R2.6)
# ---------------------------------------------------------------------------


def parse(
    markdown: str,
    source: str,
    document: str,
    version: str,
) -> SectionedDocument:
    """Extract section headings from ``markdown`` and index each section.

    Dispatches to the per-source grammar registered in ``_GRAMMARS``, falling
    back to :func:`_generic_grammar` for any (source, document) pair without
    a dedicated grammar. The FG23/5 ↔ FG22/5 collision detector runs before
    parsing to refuse mis-routed ingestion.

    Args:
        markdown: Markdown body produced by :mod:`pdf_to_md` or :mod:`html_to_md`.
        source:   Regulator slug, must be in :data:`ALLOWED_SOURCES`.
        document: Doc slug, must be in :data:`KNOWN_DOCUMENT_SLUGS`.
        version:  Version slug, must match :data:`VERSION_RE`.

    Returns:
        :class:`SectionedDocument` with every heading-indexed section keyed by
        its dot-notation path (e.g. ``"B.2.2"``, ``"P1.2"``, ``"MPS"``).

    Raises:
        ValueError: on invalid ``source`` / ``document`` / ``version``, on any
            extracted section id that violates :func:`validate_schema`, or
            when :func:`_detect_collision` fires on a confusable-sibling
            document.
    """
    if source not in ALLOWED_SOURCES:
        raise ValueError(f"source {source!r} not in {sorted(ALLOWED_SOURCES)}")
    if document not in KNOWN_DOCUMENT_SLUGS:
        raise ValueError(
            f"document {document!r} not in KNOWN_DOCUMENT_SLUGS; "
            "add it to the frozenset in section_ids.py and document it in "
            "docs/r2_normalize_design.md before use"
        )
    if not VERSION_RE.match(version):
        raise ValueError(f"version {version!r} does not match v<YYYY>(-<MM>)?")

    _detect_collision(markdown, document)

    grammar = _grammar_for(source, document)
    sections = _split_sections(markdown, grammar)

    for section_path in sections:
        validate_schema(
            SectionId(source=source, document=document, version=version, section=section_path)
        )

    sha256 = hashlib.sha256(markdown.encode("utf-8")).hexdigest()
    return SectionedDocument(
        source=source,
        document=document,
        version=version,
        sections=sections,
        raw_markdown=markdown,
        sha256=sha256,
    )
