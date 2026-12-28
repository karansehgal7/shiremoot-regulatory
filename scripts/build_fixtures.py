"""Build the two committed synthetic regulator-style PDF fixtures.

Not shipped in the test wheel; this script is for reproducibility of what we
committed at tests/fixtures/pdf/.
"""

from __future__ import annotations

from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer

OUT_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "pdf"


def _heading(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text, style)


def _body(text: str, style: ParagraphStyle) -> Paragraph:
    return Paragraph(text, style)


def build_minimal_sample() -> None:
    """A valid tiny PDF — one page with enough text to clear the 50-char
    extraction threshold. Used by API-shape tests to exercise the public API
    without needing a full regulator document.
    """
    path = OUT_DIR / "minimal_sample.pdf"
    styles = getSampleStyleSheet()
    doc = SimpleDocTemplate(str(path), pagesize=A4)
    story = [
        Paragraph(
            "Minimal PDF fixture for R2.2 API-shape tests. This body has "
            "enough text to clear the 50-char-per-page extraction threshold "
            "so the minimal case exercises the happy path of pdf_to_markdown.",
            styles["BodyText"],
        ),
    ]
    doc.build(story)


def build_synthetic_regulator_sample() -> None:
    """A multi-page synthetic PDF exercising all three regex heading paths.

    Covers:
    - Part A / Part B / Part C / Part D (FG-style)
    - 1., 1.1, 1.1.1 numbered sections (PRA SS-style)
    - Chapter 1 / Section 1 (BoE WP-style)
    """
    path = OUT_DIR / "synthetic_regulator.pdf"
    styles = getSampleStyleSheet()
    body = styles["BodyText"]
    h1 = ParagraphStyle("h1", parent=styles["Heading1"], fontSize=16, spaceAfter=10)
    h2 = ParagraphStyle("h2", parent=styles["Heading2"], fontSize=13, spaceAfter=8)

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        topMargin=25 * mm,
        bottomMargin=25 * mm,
        leftMargin=25 * mm,
        rightMargin=25 * mm,
    )

    story = [
        _heading("Part A: Introduction and interpretation", h1),
        Spacer(1, 6),
        _body(
            "This fixture simulates an FCA finalised-guidance document with the "
            "canonical four-part structure. Firms should read this guidance "
            "alongside the relevant Handbook provisions.",
            body,
        ),
        Spacer(1, 10),
        _heading("Part B: Proportionality levels", h1),
        Spacer(1, 6),
        _body(
            "This part sets out the proportionality framework for dual-regulated "
            "firms subject to the SYSC 19D remuneration rules.",
            body,
        ),
        PageBreak(),
        # SS-style numbered sections
        _heading("1. Introduction", h1),
        Spacer(1, 6),
        _body(
            "This supervisory statement sets out the Prudential Regulation "
            "Authority's expectations for the identification, measurement, and "
            "management of model risk.",
            body,
        ),
        Spacer(1, 10),
        _heading("1.1 Scope of application", h2),
        _body(
            "This statement applies to banks, building societies, and PRA-designated firms.",
            body,
        ),
        Spacer(1, 10),
        _heading("1.2 Interaction with other requirements", h2),
        _body(
            "This statement complements Principle 3 and the broader SS1/23 model-risk framework.",
            body,
        ),
        Spacer(1, 10),
        _heading("2. Model inventory and governance", h1),
        _body(
            "Firms should maintain a comprehensive model inventory and establish "
            "proportionate governance arrangements.",
            body,
        ),
        PageBreak(),
        # BoE WP-style chapter/section
        _heading("Chapter 1 Overview", h1),
        Spacer(1, 6),
        _body(
            "This working paper investigates the transmission of monetary policy "
            "through the banking channel.",
            body,
        ),
        Spacer(1, 10),
        _heading("Section 1 Methodology", h1),
        _body(
            "We use a panel of UK bank-level observations spanning 2000-2024 and "
            "estimate a two-way fixed-effects model.",
            body,
        ),
        _heading("Part C: Division of firms into proportionality levels", h1),
        Spacer(1, 6),
        _body(
            "Firms are allocated to one of three proportionality levels based on "
            "their total assets and the materiality of their trading activities.",
            body,
        ),
        Spacer(1, 10),
        _heading("Part D: Guidance to firms in particular proportionality level", h1),
        Spacer(1, 6),
        _body(
            "Level 1 firms are expected to apply the full set of rules without "
            "modification.",
            body,
        ),
    ]

    doc.build(story)


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    build_minimal_sample()
    build_synthetic_regulator_sample()
    print(f"Built: {OUT_DIR / 'minimal_sample.pdf'}")
    print(f"Built: {OUT_DIR / 'synthetic_regulator.pdf'}")
