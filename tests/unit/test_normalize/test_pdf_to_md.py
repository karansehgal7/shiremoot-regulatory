"""R2.2 PDF to Markdown tests.

Exercises three layers:

1. **API contract tests** - run against ``tests/fixtures/pdf/minimal_sample.pdf``,
   always present in the repo. Covers the ``PdfConversionResult`` shape and
   the explicit error paths (missing file, wrong extension).

2. **Synthetic regulator tests** - run against
   ``tests/fixtures/pdf/synthetic_regulator.pdf``, always present in the repo.
   Covers every regex heading grammar (Part A, numbered sections, Chapter N)
   so the heading dispatcher is exercised without needing network access.

3. **Real regulator fixture tests** - skipped unless the user has downloaded
   PRA SS1/23, PRA SS2/19, and BoE MPR May 2024 via
   ``scripts/fetch_r2_fixtures.py``. These are integration-grade smoke tests
   that confirm the pipeline handles the three real regulator doctypes we
   harvest in R1.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from shiremoot_regulatory.normalize.pdf_to_md import (
    PdfConversionResult,
    PdfExtractionError,
    pdf_to_markdown,
)

_FIXTURE_DIR = Path(__file__).resolve().parent.parent.parent / "fixtures" / "pdf"
_MINIMAL_PDF = _FIXTURE_DIR / "minimal_sample.pdf"
_SYNTHETIC_PDF = _FIXTURE_DIR / "synthetic_regulator.pdf"
_SS1_23_PDF = _FIXTURE_DIR / "pra_ss1_23.pdf"
_SS2_19_PDF = _FIXTURE_DIR / "pra_ss2_19.pdf"
_MPR_PDF = _FIXTURE_DIR / "boe_mpr_may_2024.pdf"


# ---------------------------------------------------------------------------
# Layer 1: API-shape contract (R2.1 scaffold xfail flips to passing here)
# ---------------------------------------------------------------------------


def test_pdf_to_markdown_api_shape() -> None:
    """Public API returns the right types on a valid minimal PDF.

    This test was the R2.1 scaffold placeholder marked strict-xfail with reason
    "pdf_to_markdown lands in R2.2". It flips to passing in this PR.
    """
    result = pdf_to_markdown(_MINIMAL_PDF)
    assert isinstance(result, PdfConversionResult)
    assert isinstance(result.markdown, str)
    assert result.page_count > 0
    assert result.extracted_chars > 0
    assert result.heading_strategy in {
        "fg_part",
        "ss_numbered",
        "boe_chapter",
        "mixed",
        "none",
    }


def test_pdf_to_markdown_accepts_str_path() -> None:
    """Both ``pathlib.Path`` and ``str`` are accepted for ``pdf_path``."""
    result = pdf_to_markdown(str(_MINIMAL_PDF))
    assert isinstance(result, PdfConversionResult)


def test_pdf_to_markdown_raises_on_missing_file(tmp_path: Path) -> None:
    """A missing path must raise ``FileNotFoundError`` with the path echoed."""
    missing = tmp_path / "does_not_exist.pdf"
    with pytest.raises(FileNotFoundError, match="does_not_exist.pdf"):
        pdf_to_markdown(missing)


def test_pdf_to_markdown_raises_on_non_pdf_extension(tmp_path: Path) -> None:
    """A non-PDF path must raise ``ValueError``.

    This guards against accidentally handing the HTML path to the PDF reader.
    """
    txt_file = tmp_path / "not_a_pdf.txt"
    txt_file.write_text("hello")
    with pytest.raises(ValueError, match="\\.pdf extension"):
        pdf_to_markdown(txt_file)


def test_pdf_to_markdown_raises_on_blank_pdf(tmp_path: Path) -> None:
    """A PDF whose pages yield <50 chars raises ``PdfExtractionError``.

    OCR fallback that would recover scanned PDFs lives in R2.2.1; for R2.2
    we surface the failure explicitly rather than silently emit an empty doc.

    ``reportlab`` is used only here to synthesise a blank PDF on the fly;
    it is NOT a runtime dependency of the package and NOT in ``[dev]``
    extras (it is only needed when regenerating committed fixtures via
    ``scripts/build_fixtures.py``). We ``importorskip`` so CI stays green
    on a clean ``pip install -e ".[dev]"`` while still exercising the
    code path for devs who have reportlab installed locally.
    """
    pytest.importorskip(
        "reportlab",
        reason="reportlab not installed; install via `pip install reportlab` to run this test",
    )
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    blank = tmp_path / "blank.pdf"
    canvas_obj = canvas.Canvas(str(blank), pagesize=A4)
    canvas_obj.drawString(72, 720, "  ")
    canvas_obj.save()

    with pytest.raises(PdfExtractionError, match="image-only|extractable characters"):
        pdf_to_markdown(blank)


# ---------------------------------------------------------------------------
# Layer 2: synthetic regulator PDF exercises every regex heading grammar
# ---------------------------------------------------------------------------


def test_pdf_to_markdown_on_synthetic_annotates_fg_parts() -> None:
    """The synthetic fixture has Part A / Part B / Part C / Part D headings."""
    result = pdf_to_markdown(_SYNTHETIC_PDF)
    # All four Part headings should appear as ATX # headings
    assert "# Part A" in result.markdown
    assert "# Part B" in result.markdown
    assert "# Part C" in result.markdown
    assert "# Part D" in result.markdown


def test_pdf_to_markdown_on_synthetic_annotates_ss_numbered_sections() -> None:
    """The synthetic fixture has 1., 1.1, 1.2, 2. PRA SS-style sections."""
    result = pdf_to_markdown(_SYNTHETIC_PDF)
    # Depth-1 numbered sections render as ## N
    assert "## 1 " in result.markdown
    assert "## 2 " in result.markdown
    # Depth-2 numbered sections render as ### N.N
    assert "### 1.1 " in result.markdown
    assert "### 1.2 " in result.markdown


def test_pdf_to_markdown_on_synthetic_annotates_boe_chapters() -> None:
    """The synthetic fixture has Chapter 1 and Section 1 BoE WP-style headings."""
    result = pdf_to_markdown(_SYNTHETIC_PDF)
    assert "# Chapter 1" in result.markdown
    assert "# Section 1" in result.markdown


def test_pdf_to_markdown_on_synthetic_reports_mixed_strategy() -> None:
    """The synthetic fixture exercises all three grammars, so strategy is ``mixed``."""
    result = pdf_to_markdown(_SYNTHETIC_PDF)
    assert result.heading_strategy == "mixed"
    assert result.page_count >= 3


# ---------------------------------------------------------------------------
# Layer 3: real regulator fixtures (skipif-guarded; fetch via scripts/)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    not _SS1_23_PDF.exists(),
    reason=(
        "PRA SS1/23 fixture missing - download locally via `python scripts/fetch_r2_fixtures.py`"
    ),
)
def test_pdf_to_markdown_on_pra_ss1_23() -> None:
    """Smoke test on the real PRA SS1/23 PDF.

    Expectations:
    - Multi-page extract with >1000 chars (SS1/23 is substantive).
    - At least one PRA SS-style numbered section heading was annotated.
    """
    result = pdf_to_markdown(_SS1_23_PDF)
    assert result.page_count > 1
    assert result.extracted_chars > 1000
    assert result.heading_strategy in {"ss_numbered", "mixed"}


@pytest.mark.skipif(
    not _SS2_19_PDF.exists(),
    reason=(
        "PRA SS2/19 fixture missing - download locally via `python scripts/fetch_r2_fixtures.py`"
    ),
)
def test_pdf_to_markdown_on_pra_ss2_19() -> None:
    """Smoke test on the real PRA SS2/19 PDF (climate risk expectations)."""
    result = pdf_to_markdown(_SS2_19_PDF)
    assert result.page_count > 1
    assert result.extracted_chars > 1000
    assert result.heading_strategy in {"ss_numbered", "mixed"}


@pytest.mark.skipif(
    not _MPR_PDF.exists(),
    reason=(
        "BoE MPR May 2024 fixture missing - download locally via "
        "`python scripts/fetch_r2_fixtures.py`"
    ),
)
def test_pdf_to_markdown_on_boe_mpr_may_2024() -> None:
    """Smoke test on the real BoE May 2024 Monetary Policy Report PDF."""
    result = pdf_to_markdown(_MPR_PDF)
    assert result.page_count > 1
    assert result.extracted_chars > 1000
