"""
pdf_to_md.py
============

R2.2 implementation: regulator PDF to section-structured Markdown.

Approach:
    1. pdfplumber char-level text extraction, concatenated across pages.
    2. Regex-based heading annotation for the three regulator doctypes we
       harvest in R1:

       * FG-style ("Part A", "Part B", ...):
         ``^Part\\s+[A-Z](?::|\\s|\\.|$)`` becomes an ATX ``# Part X`` heading.
       * PRA SS-style numbered sections (``1.``, ``1.1``, ``1.1.1``):
         ``^\\d+(?:\\.\\d+)*\\s+[A-Z]`` becomes ``## N.N.N`` with ``#`` depth
         equal to one plus the dot count.
       * BoE WP / MPR-style ("Chapter 1", "Section 2"):
         ``^(Chapter|Section)\\s+\\d+`` becomes ``# Chapter/Section N``.

    3. KMeans font-size clustering is explicitly OUT OF SCOPE for R2.2; it is
       tracked in ``docs/r2_normalize_design.md`` as an optional refinement for
       R2.2.1 if any reviewer-raised example falls outside the three regex
       grammars above. Over the three R1-harvested regulator fixture PDFs the
       regex grammars cover every heading we need for section-ID extraction in
       R2.3.

    4. pytesseract OCR fallback is deferred to R2.2.1; it triggers when a page
       yields ``< 50`` extracted characters. For R2.2 we raise a clear
       ``PdfExtractionError`` instead of silently producing an empty document,
       so the reviewer-visible failure mode is a surfaced exception rather than
       a quietly-dropped page.

Downstream (R2.3) ``section_ids.parse`` consumes the Markdown this module
produces and extracts the ``source/document/version/section`` schema identifiers
pinned in the R2.1 design doc.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pdfplumber

HeadingStrategy = Literal["fg_part", "ss_numbered", "boe_chapter", "mixed", "none"]
"""Which regex grammar supplied at least one heading.

``fg_part``       - At least one ``Part A/B/...`` heading matched (FCA FG style).
``ss_numbered``   - At least one numbered ``N.``/``N.N`` section matched (PRA SS style).
``boe_chapter``   - At least one ``Chapter N`` / ``Section N`` heading matched (BoE WP).
``mixed``         - More than one of the three grammars matched (e.g. FG with
                    numbered sub-paragraphs); downstream parsers must handle
                    heterogeneous heading levels.
``none``          - No grammar matched; the output is plain-text Markdown with
                    no injected ``#`` headings. ``section_ids.parse`` is
                    expected to raise a diagnostic ``ValueError`` on this.
"""


_MIN_CHARS_PER_PAGE_FOR_TEXT: int = 50
"""Below this per-page char count we treat the page as image-only / scanned.

OCR is R2.2.1 scope; for R2.2 we raise ``PdfExtractionError`` to surface the
failure rather than silently drop the page.
"""


# Regex patterns. All are MULTILINE-anchored at the start of a line so that
# text-mid matches like "see Part A above" are not promoted to headings.
_FG_PART_RE = re.compile(
    r"^(Part\s+[A-Z])(?=:|\s|\.|$)",
    flags=re.MULTILINE,
)
_SS_NUMBERED_RE = re.compile(
    r"^(\d+(?:\.\d+)*)\.?\s+(?=[A-Z])",
    flags=re.MULTILINE,
)
_BOE_CHAPTER_RE = re.compile(
    r"^(Chapter|Section)\s+(\d+)",
    flags=re.MULTILINE,
)
# PRA SS1/23 Principle headings. Without promoting these, section_ids._pra_ss_grammar
# never flips state["in_principles"] = True, so Principle 1.2 (model inventory)
# emits as plain "1.2" instead of "P1.2" and collides with Introduction paragraph 1.2
# (scope). The P-prefix convention locked 28 Dec 2026 depends on this promotion.
_PRA_PRINCIPLE_RE = re.compile(
    r"^(Principle\s+\d+)\b",
    flags=re.MULTILINE,
)
# FCA PRIN sections with letter-containing prefixes: "2A.1", "2A.4.6", "2A.1.17".
# Pure-digit paths like "2.1" are already caught by _SS_NUMBERED_RE. This extension
# catches the Consumer Duty (PRIN 2A) and related alphanumeric handbook sections.
_FCA_PRIN_ALPHANUM_RE = re.compile(
    r"^((?:\d+[A-Z])(?:\.\d+)*)\.?\s+(?=[A-Z])",
    flags=re.MULTILINE,
)
# BoE Monetary Policy Report: "Monetary Policy Summary" is the MPS front-matter
# section referenced in R4 benchmark pair mpr-001. Promoting it to a markdown
# heading lets _boe_mpr_grammar._MPS_RE emit the "MPS" section id.
_BOE_MPS_RE = re.compile(
    r"^(Monetary\s+Policy\s+Summary)\b",
    flags=re.MULTILINE | re.IGNORECASE,
)


@dataclass(frozen=True)
class PdfConversionResult:
    """Outcome of a single ``pdf_to_markdown`` conversion.

    ``markdown`` is the section-annotated Markdown body; ``page_count`` and
    ``extracted_chars`` support the R2.5 manifest layer's reproducibility
    accounting, and ``heading_strategy`` records which regex grammar fired so
    that downstream ``section_ids.parse`` can dispatch to the right per-source
    parser.
    """

    markdown: str
    page_count: int
    extracted_chars: int
    heading_strategy: HeadingStrategy


class PdfExtractionError(RuntimeError):
    """Raised when a PDF yields too little extractable text to be useful.

    R2.2 surfaces this explicitly rather than silently emit an empty document;
    OCR fallback that would recover scanned PDFs lives in R2.2.1.
    """


def _annotate_headings(body: str) -> tuple[str, HeadingStrategy]:
    """Inject ATX ``#`` heading markers based on the regulator grammars.

    Returns the annotated body and the ``HeadingStrategy`` label describing
    which grammar family(ies) matched. Six promoter regexes run, grouped into
    three strategy families: ``fg_part`` (FCA FG + FCA PRIN alphanumeric),
    ``ss_numbered`` (PRA SS numeric + PRA Principle), ``boe_chapter``
    (BoE Chapter/Section + BoE MPS). More than one family firing yields
    ``mixed``; none firing yields ``none``.
    """
    fg_hit = bool(_FG_PART_RE.search(body))
    ss_hit = bool(_SS_NUMBERED_RE.search(body))
    boe_hit = bool(_BOE_CHAPTER_RE.search(body))
    pra_principle_hit = bool(_PRA_PRINCIPLE_RE.search(body))
    fca_prin_alnum_hit = bool(_FCA_PRIN_ALPHANUM_RE.search(body))
    boe_mps_hit = bool(_BOE_MPS_RE.search(body))

    annotated = body
    if fg_hit:
        annotated = _FG_PART_RE.sub(r"# \1", annotated)
    if ss_hit:

        def _ss_repl(match: re.Match[str]) -> str:
            section_number = match.group(1)
            depth = section_number.count(".") + 1
            hashes = "#" * min(depth + 1, 6)
            return f"{hashes} {section_number} "

        annotated = _SS_NUMBERED_RE.sub(_ss_repl, annotated)
    if boe_hit:
        annotated = _BOE_CHAPTER_RE.sub(r"# \1 \2", annotated)
    if pra_principle_hit:
        annotated = _PRA_PRINCIPLE_RE.sub(r"# \1", annotated)
    if fca_prin_alnum_hit:

        def _prin_alnum_repl(match: re.Match[str]) -> str:
            section_number = match.group(1)
            depth = section_number.count(".") + 1
            hashes = "#" * min(depth + 1, 6)
            return f"{hashes} {section_number} "

        annotated = _FCA_PRIN_ALPHANUM_RE.sub(_prin_alnum_repl, annotated)
    if boe_mps_hit:
        annotated = _BOE_MPS_RE.sub(r"# \1", annotated)

    # Roll new promoters into their family so HeadingStrategy stays coherent.
    ss_family_hit = ss_hit or pra_principle_hit
    fg_family_hit = fg_hit or fca_prin_alnum_hit
    boe_family_hit = boe_hit or boe_mps_hit

    strategy: HeadingStrategy
    hit_count = sum((fg_family_hit, ss_family_hit, boe_family_hit))
    if hit_count == 0:
        strategy = "none"
    elif hit_count > 1:
        strategy = "mixed"
    elif fg_family_hit:
        strategy = "fg_part"
    elif ss_family_hit:
        strategy = "ss_numbered"
    else:
        strategy = "boe_chapter"

    return annotated, strategy


def pdf_to_markdown(pdf_path: Path | str) -> PdfConversionResult:
    """Convert a regulator PDF to section-structured Markdown.

    Args:
        pdf_path: Path to a ``.pdf`` file on disk (absolute or relative to the
            working directory). A :class:`~pathlib.Path` or :class:`str` is
            accepted.

    Returns:
        A :class:`PdfConversionResult` carrying the Markdown body, the page
        count, the total extracted char count, and the regex heading strategy
        label.

    Raises:
        FileNotFoundError: If ``pdf_path`` does not exist.
        ValueError: If ``pdf_path`` does not have a ``.pdf`` extension.
        PdfExtractionError: If any page yields fewer than
            :data:`_MIN_CHARS_PER_PAGE_FOR_TEXT` extractable characters
            (deferred to OCR in R2.2.1).
    """
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")
    if path.suffix.lower() != ".pdf":
        raise ValueError(f"Expected a .pdf extension, got {path.suffix!r} (path: {path})")

    page_texts: list[str] = []
    extracted_chars = 0

    with pdfplumber.open(str(path)) as pdf:
        page_count = len(pdf.pages)
        for page_index, page in enumerate(pdf.pages, start=1):
            text = page.extract_text() or ""
            if len(text) < _MIN_CHARS_PER_PAGE_FOR_TEXT:
                raise PdfExtractionError(
                    f"Page {page_index} of {path.name} yielded only "
                    f"{len(text)} extractable characters "
                    f"(< {_MIN_CHARS_PER_PAGE_FOR_TEXT}); the page is likely "
                    "image-only. OCR fallback lands in R2.2.1."
                )
            page_texts.append(text)
            extracted_chars += len(text)

    body = "\n\n".join(page_texts)
    annotated, strategy = _annotate_headings(body)

    return PdfConversionResult(
        markdown=annotated,
        page_count=page_count,
        extracted_chars=extracted_chars,
        heading_strategy=strategy,
    )
