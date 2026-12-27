"""
pdf_to_md.py
============

R2.2 scope: PDF → Markdown with section-hierarchy preservation.

Approach (LOCKED in R2.1 design doc):
    1. pdfplumber text extraction (preserves layout + font metadata per char)
    2. Heading detection via font-size clustering (k=3: body, h2, h1)
    3. Regex fallback for regulator-standard section headers:
       - "Part A", "Part B", ...  (FG-style)
       - "1.", "1.1", "1.1.1"      (SS-style numbered)
       - "Chapter N", "Section N"  (BoE WP-style)
    4. OCR fallback via pytesseract for scanned EBA RTS docs (opt-in, deferred
       to R2.2.1 if any R1-harvested PDF has <50 chars extractable per page).

TODO(R2.2): implement pdf_to_markdown + unit tests on PRA SS1/23 + SS2/19 + BoE MPR.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PdfConversionResult:
    """Result of a PDF → Markdown conversion pass."""

    markdown: str
    page_count: int
    extracted_chars: int
    fallback_used: str | None  # None | "regex" | "ocr"


def pdf_to_markdown(pdf_path: Path | str) -> PdfConversionResult:
    """Convert a regulator PDF to section-structured Markdown.

    Args:
        pdf_path: Path to the input PDF (typically under corpus-YYYY-MM/<src>/).

    Returns:
        A :class:`PdfConversionResult` carrying the Markdown body plus metadata
        the manifest layer (R2.5) records for reproducibility (page count, char
        count, which heading-detection strategy actually fired).

    Raises:
        FileNotFoundError: if ``pdf_path`` does not resolve.
        ValueError:        if the PDF is encrypted and no password is given.
    """
    # TODO(R2.2): pdfplumber.open(pdf_path) -> char-level extraction
    # TODO(R2.2): font-size clustering via sklearn.cluster.KMeans(n=3)
    # TODO(R2.2): regex fallback when font metadata insufficient
    # TODO(R2.2.1): pytesseract OCR path for scanned EBA RTS (if any)
    raise NotImplementedError("pdf_to_markdown lands in R2.2 (PR #19)")
