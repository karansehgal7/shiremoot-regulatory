"""Tests for shiremoot_regulatory.normalize.html_to_md (R2.3).

Mirrors the R2.2 test layout:
  - argument-validation tests run on every environment (no deps)
  - synthetic-fixture tests exercise both extraction strategies
    (semantic_html + readability_fallback) against committed HTML
    fixtures in tests/fixtures/html/
  - real-regulator tests are skipif-guarded on local fixture
    presence; fetched via scripts/fetch_r2_fixtures.py (R2.2 harness)
    extended with scripts/fetch_r3_fixtures.py for the 4 HTML sources.

The api-shape test flips from xfail-strict (R2.1 scaffold baseline)
to passing here; R2.4 dedup and R2.5 metadata enrichment slices
will do the same for their own scaffold placeholders.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from shiremoot_regulatory.normalize.html_to_md import (
    HtmlConversionResult,
    HtmlExtractionError,
    html_to_markdown,
)

# ---------------------------------------------------------------------------
# Fixture paths
# ---------------------------------------------------------------------------

_FIXTURE_DIR = Path(__file__).resolve().parents[2] / "fixtures" / "html"
_SEMANTIC_FIXTURE = _FIXTURE_DIR / "semantic_page.html"
_NON_SEMANTIC_FIXTURE = _FIXTURE_DIR / "non_semantic_page.html"
_EMPTY_SHELL_FIXTURE = _FIXTURE_DIR / "empty_shell.html"

# Real-regulator fixtures — downloaded via scripts/fetch_r3_fixtures.py
_FCA_PRIN_HTML = _FIXTURE_DIR / "fca_prin.html"
_EBA_SREP_HTML = _FIXTURE_DIR / "eba_srep.html"
_PRA_POLICY_INDEX_HTML = _FIXTURE_DIR / "pra_policy_index.html"
_BOE_FS_SITEMAP_HTML = _FIXTURE_DIR / "boe_fs_sitemap.html"


# ---------------------------------------------------------------------------
# Argument-validation layer (runs everywhere, no deps required past bs4)
# ---------------------------------------------------------------------------


def test_html_to_markdown_api_shape() -> None:
    """Flips the R2.1 scaffold xfail: public contract is in place."""
    result = html_to_markdown(_SEMANTIC_FIXTURE)
    assert isinstance(result, HtmlConversionResult)
    assert isinstance(result.markdown, str)
    assert isinstance(result.source_chars, int)
    assert isinstance(result.extracted_chars, int)
    assert isinstance(result.extraction_strategy, str)
    assert result.extraction_strategy in {"semantic_html", "readability_fallback"}


def test_html_to_markdown_accepts_str_path() -> None:
    """Str paths are accepted (ergonomic convenience for the pipeline)."""
    result = html_to_markdown(str(_SEMANTIC_FIXTURE))
    assert isinstance(result, HtmlConversionResult)


def test_html_to_markdown_raises_on_missing_file(tmp_path: Path) -> None:
    """Missing file surfaces ``FileNotFoundError`` cleanly."""
    missing = tmp_path / "does_not_exist.html"
    with pytest.raises(FileNotFoundError, match="HTML file not found"):
        html_to_markdown(missing)


def test_html_to_markdown_raises_on_non_html_extension(tmp_path: Path) -> None:
    """A non-HTML path raises ``ValueError``.

    Guards against accidentally handing the PDF reader's path to the
    HTML reader (and vice versa — pdf_to_markdown does the mirror check).
    """
    pdf_file = tmp_path / "not_an_html.pdf"
    pdf_file.write_text("%PDF-1.4 fake")
    with pytest.raises(ValueError, match=r"\.html or \.htm extension"):
        html_to_markdown(pdf_file)


def test_html_to_markdown_raises_on_empty_shell() -> None:
    """A JS-only SPA shell with no extractable content raises.

    The SPA shell fixture has an empty ``<div id="root">`` plus a
    script comment — zero semantic text content, which is below the
    50-char threshold. This exercises the ``HtmlExtractionError``
    path that downstream R2.4 dedup relies on to skip unusable pages.
    """
    with pytest.raises(HtmlExtractionError, match="extractable characters"):
        html_to_markdown(_EMPTY_SHELL_FIXTURE)


# ---------------------------------------------------------------------------
# Synthetic-fixture layer (exercises both extraction strategies)
# ---------------------------------------------------------------------------


def test_semantic_html_uses_tag_structure() -> None:
    """Pages with h1-h6 tags are converted via the semantic_html strategy."""
    result = html_to_markdown(_SEMANTIC_FIXTURE)
    assert result.extraction_strategy == "semantic_html"
    # h1 headings become `# ` in ATX Markdown
    assert "# Part A: Introduction and interpretation" in result.markdown
    assert "# Part B: Proportionality levels" in result.markdown
    # h2 become `## `, h3 become `### `
    assert "## A.1 Application" in result.markdown
    assert "### B.1.1 Full application" in result.markdown


def test_semantic_html_preserves_tables() -> None:
    """Tables survive conversion (critical for regulator policy tables)."""
    result = html_to_markdown(_SEMANTIC_FIXTURE)
    # markdownify emits GFM-style pipe tables; check for column headers
    assert "Firm size" in result.markdown
    assert "Modification allowed" in result.markdown


def test_semantic_html_preserves_lists() -> None:
    """Ordered and unordered lists survive conversion."""
    result = html_to_markdown(_SEMANTIC_FIXTURE)
    assert "FG23/5" in result.markdown
    assert "FG23/6" in result.markdown


def test_semantic_html_strips_nav_footer_script() -> None:
    """Nav, footer and script tags are stripped before conversion.

    This is a key invariant: without it, every regulator page would
    carry site-chrome noise ("Home | About | Contact | Copyright")
    into the corpus, degrading retrieval quality in R3 dense RAG.
    """
    result = html_to_markdown(_SEMANTIC_FIXTURE)
    # Site chrome strings that must NOT appear
    assert "Home" not in result.markdown
    assert "Copyright regulator footer" not in result.markdown
    assert "site chrome JS" not in result.markdown


def test_non_semantic_html_falls_back_to_readability() -> None:
    """Pages without h1-h6 tags use the readability_fallback strategy."""
    result = html_to_markdown(_NON_SEMANTIC_FIXTURE)
    assert result.extraction_strategy == "readability_fallback"
    # Main content should be preserved
    assert "statements of policy" in result.markdown
    # Footer boilerplate should be excluded by readability
    assert "cookies notice" not in result.markdown


def test_extracted_chars_tracks_meaningful_content() -> None:
    """``extracted_chars`` reflects extracted text, not raw HTML."""
    result = html_to_markdown(_SEMANTIC_FIXTURE)
    assert result.extracted_chars < result.source_chars
    assert result.extracted_chars > _MIN_EXTRACTED_CHARS_FOR_TEST


# Local constant used only by the above test; mirrors module's
# _MIN_EXTRACTED_CHARS. Kept separate to avoid importing a private name.
_MIN_EXTRACTED_CHARS_FOR_TEST = 50


# ---------------------------------------------------------------------------
# Real-regulator layer (skipped locally unless fixtures are fetched)
# ---------------------------------------------------------------------------


@pytest.mark.skipif(
    not _FCA_PRIN_HTML.exists(),
    reason="FCA PRIN fixture missing - download locally via `python scripts/fetch_r3_fixtures.py`",
)
def test_html_to_markdown_on_fca_prin() -> None:
    """Real FCA Handbook PRIN page converts without raising."""
    result = html_to_markdown(_FCA_PRIN_HTML)
    assert result.extracted_chars > 500
    assert isinstance(result.markdown, str)


@pytest.mark.skipif(
    not _EBA_SREP_HTML.exists(),
    reason="EBA SREP fixture missing - download locally via `python scripts/fetch_r3_fixtures.py`",
)
def test_html_to_markdown_on_eba_srep() -> None:
    """Real EBA Single Rulebook SREP page converts without raising."""
    result = html_to_markdown(_EBA_SREP_HTML)
    assert result.extracted_chars > 500
    assert isinstance(result.markdown, str)


@pytest.mark.skipif(
    not _PRA_POLICY_INDEX_HTML.exists(),
    reason=(
        "PRA Policy Index fixture missing - download locally via "
        "`python scripts/fetch_r3_fixtures.py`"
    ),
)
def test_html_to_markdown_on_pra_policy_index() -> None:
    """Real PRA Prudential and Resolution Policy Index converts without raising."""
    result = html_to_markdown(_PRA_POLICY_INDEX_HTML)
    assert result.extracted_chars > 500
    assert isinstance(result.markdown, str)


@pytest.mark.skipif(
    not _BOE_FS_SITEMAP_HTML.exists(),
    reason=(
        "BoE FS sitemap fixture missing - download locally via "
        "`python scripts/fetch_r3_fixtures.py`"
    ),
)
def test_html_to_markdown_on_boe_fs_sitemap() -> None:
    """Real BoE Financial Stability sitemap converts without raising."""
    result = html_to_markdown(_BOE_FS_SITEMAP_HTML)
    assert result.extracted_chars > 500
    assert isinstance(result.markdown, str)
