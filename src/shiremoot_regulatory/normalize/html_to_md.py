"""HTML -> Markdown normalisation for regulator corpus documents.

This module is the HTML arm of R2 corpus normalisation (R2.3), mirroring
the PDF arm shipped in R2.2 (``pdf_to_md.py``). It converts HTML pages
from regulator websites into Markdown while preserving the semantic
structure that downstream slices depend on: section headings, tables,
ordered/unordered lists and inline hyperlinks.

Target sources (4 of the 12 R1-verified corpus URLs are HTML, not PDF):
    - FCA Handbook pages (PRIN, SYSC, COBS, etc.)
    - EBA Single Rulebook pages (versioned SREP guidelines)
    - PRA Prudential and Resolution Policy Index
    - BoE Financial Stability sitemap

Extraction strategy (two-arm, selected per page):
    "semantic_html":
        Page contains explicit h1-h6 heading tags. We strip nav, footer,
        aside, script, style, form and header tags, then convert the
        remaining body HTML directly. Most FCA and EBA pages hit this
        arm.
    "readability_fallback":
        Page has no semantic headings (e.g. all-div layout, SPA shell).
        We defer to readability-lxml's Document.summary to pick the
        main content region, then convert.

Section IDs under the R2.1-locked schema ``source/document/version/section``
are preserved by downstream enrichment in R2.5; this module keeps h1-h6
intact so the enricher can anchor them. Discarding heading hierarchy
here would silently collapse the hierarchy that the R5-R6 GRPO citation
reward scores against.

Raises ``HtmlExtractionError`` when a page yields fewer than 50 characters
of extractable text. This is the semantic analog of ``PdfExtractionError``
and signals the caller (R2.4 dedup, R2.5 metadata enrichment) to skip
the page rather than emit empty Markdown.

Dependencies: beautifulsoup4, readability-lxml, markdownify. All pinned
in the ``[normalize]`` optional-dependencies group. The ``readability``
module's missing imports are handled via ``[[tool.mypy.overrides]]`` in
pyproject.toml so the module type-checks under both ``[dev]``-only (CI)
and ``[dev,normalize]`` (local dev) installs — no brittle inline ignore
comments that drift between environments.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final

_ALLOWED_EXTENSIONS: Final[frozenset[str]] = frozenset({".html", ".htm"})
_MIN_EXTRACTED_CHARS: Final[int] = 50
_STRIP_TAGS: Final[tuple[str, ...]] = (
    "nav",
    "footer",
    "script",
    "style",
    "aside",
    "form",
    "header",
    "noscript",
)


class HtmlExtractionError(RuntimeError):
    """Raised when HTML extraction yields no usable content.

    Signals that a page cannot be reliably converted to Markdown (empty
    body, all-navigation page, JS-only SPA shell). Downstream slices
    skip such pages rather than silently emit empty documents.
    """


@dataclass(frozen=True)
class HtmlConversionResult:
    """Result of an ``html_to_markdown`` call.

    Attributes:
        markdown: The converted Markdown text.
        source_chars: Character count of the raw HTML input.
        extracted_chars: Character count of the extracted main-content
            text (before Markdown conversion, after stripping nav /
            footer / script / etc.).
        extraction_strategy: One of ``"semantic_html"`` (page has h1-h6
            tags; we used the tag structure directly) or
            ``"readability_fallback"`` (no semantic headings; we used
            readability-lxml to pick the main content region).
    """

    markdown: str
    source_chars: int
    extracted_chars: int
    extraction_strategy: str


def _strip_boilerplate_tags(soup_body: object) -> None:
    """Remove nav, footer, script, style, aside, form, header, noscript.

    Operates in-place on a bs4 Tag. Called before semantic_html
    conversion so the resulting Markdown does not carry site chrome.
    """
    # Local import keeps bs4 out of the module import surface
    from bs4 import Tag

    if not isinstance(soup_body, Tag):
        return
    for tag_name in _STRIP_TAGS:
        for tag in soup_body.find_all(tag_name):
            tag.decompose()


def html_to_markdown(html_path: Path | str) -> HtmlConversionResult:
    """Convert a regulator-corpus HTML file to Markdown.

    Args:
        html_path: Path to an .html or .htm file. Str paths are accepted
            and converted to ``Path`` internally.

    Returns:
        ``HtmlConversionResult`` with the converted Markdown, source
        character count, extracted character count and extraction
        strategy used.

    Raises:
        FileNotFoundError: If ``html_path`` does not exist on disk.
        ValueError: If ``html_path`` does not have an .html or .htm
            extension (guards against handing a PDF to the HTML
            reader; the extension check is cheap and catches the
            common pipeline bug of mixing up file types).
        HtmlExtractionError: If the page yields fewer than 50
            characters of extractable content. The semantic analog
            of ``PdfExtractionError`` from the R2.2 PDF arm.
    """
    # Local imports to defer heavy deps until actually called; keeps
    # test collection fast when normalize extras are not installed.
    # readability's missing-import behaviour is handled via a mypy
    # override in pyproject.toml (not an inline # type: ignore which
    # drifts between environments where the package is or is not
    # installed).
    from bs4 import BeautifulSoup
    from markdownify import markdownify as md
    from readability import Document

    path = Path(html_path)

    if not path.exists():
        raise FileNotFoundError(f"HTML file not found: {path}")

    if path.suffix.lower() not in _ALLOWED_EXTENSIONS:
        raise ValueError(f"Expected a .html or .htm extension, got {path.suffix!r} (path: {path})")

    raw_html = path.read_text(encoding="utf-8", errors="replace")
    source_chars = len(raw_html)

    soup = BeautifulSoup(raw_html, "html.parser")
    has_semantic_headings = bool(soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6"]))

    strategy: str
    extracted_html: str

    if has_semantic_headings:
        strategy = "semantic_html"
        _strip_boilerplate_tags(soup.body if soup.body is not None else soup)
        extracted_html = str(soup.body) if soup.body is not None else str(soup)
    else:
        strategy = "readability_fallback"
        doc = Document(raw_html)
        extracted_html = doc.summary(html_partial=True)

    extracted_text = BeautifulSoup(extracted_html, "html.parser").get_text(strip=True)
    extracted_chars = len(extracted_text)

    if extracted_chars < _MIN_EXTRACTED_CHARS:
        raise HtmlExtractionError(
            f"HTML yielded only {extracted_chars} extractable characters "
            f"(path: {path}); page may be JS-only, empty, or all-navigation"
        )

    markdown = md(extracted_html, heading_style="ATX", strip=["img"])

    return HtmlConversionResult(
        markdown=markdown,
        source_chars=source_chars,
        extracted_chars=extracted_chars,
        extraction_strategy=strategy,
    )
