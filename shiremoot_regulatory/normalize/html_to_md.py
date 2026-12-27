"""
html_to_md.py
=============

R2.3 scope: HTML → Markdown with anchor + section-hierarchy preservation.

Approach (LOCKED in R2.1 design doc):
    1. BeautifulSoup parse of the raw HTML (harvested by R1 httpx client).
    2. Boilerplate strip: nav, footer, cookie banners, "Related documents" blocks
       per-source via CSS-selector allowlist (keeps patterns site-specific and
       auditable rather than running readability-style heuristics).
    3. markdownify conversion with custom <h1>-<h6> → ATX heading rules so
       section-id extractor (section_ids.py) sees consistent heading levels.
    4. Anchor preservation: every <a id="..."> becomes a trailing
       ``{#anchor-id}`` after the heading, so cross-doc references survive the
       conversion for R2.4 reference-graph enrichment.

TODO(R2.3): implement html_to_markdown + unit tests on
    - FCA Handbook PRIN
    - EBA Single Rulebook SREP 2022 archive
    - BoE Financial Stability sitemap landing
    - FG23/5 PDF-as-HTML variant (if FCA publishes an HTML companion)
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class HtmlConversionResult:
    """Result of an HTML → Markdown conversion pass."""

    markdown: str
    boilerplate_stripped_bytes: int
    anchors_preserved: int
    source_slug: str  # e.g. "fca", "eba", "boe" — selects boilerplate ruleset


# Per-source boilerplate strip rules. Each entry is a list of CSS selectors
# whose matched elements are removed before markdownify runs. Keeping this
# table in-module (vs a YAML file) makes the rules reviewable in the same PR
# as the code that applies them.
# TODO(R2.3): populate with real selectors once the R1-harvested HTML is in
# docs/r2_html_samples/ for inspection.
BOILERPLATE_SELECTORS: dict[str, list[str]] = {
    "pra":  ["nav", "footer", ".boe-nav", ".cookie-banner"],
    "fca":  ["nav", "footer", ".fca-site-nav", ".footer-wrap"],
    "eba":  ["nav", "footer", ".eba-breadcrumb", "#cookies"],
    "boe":  ["nav", "footer", ".boe-nav", ".cookie-banner"],
}


def html_to_markdown(
    html_bytes: bytes,
    source_slug: str,
) -> HtmlConversionResult:
    """Convert regulator HTML to section-structured Markdown.

    Args:
        html_bytes:  Raw bytes as captured by the R1 httpx GET + SHA-256 sidecar.
        source_slug: One of {"pra", "fca", "eba", "boe"}; selects the
                     boilerplate strip ruleset above.

    Returns:
        :class:`HtmlConversionResult` with the Markdown body plus accounting
        the R2.5 manifest layer records.

    Raises:
        KeyError:  if ``source_slug`` is not in :data:`BOILERPLATE_SELECTORS`.
        ValueError: if the HTML cannot be parsed (empty / binary input).
    """
    # TODO(R2.3): BeautifulSoup(html_bytes, "lxml")
    # TODO(R2.3): strip elements matching BOILERPLATE_SELECTORS[source_slug]
    # TODO(R2.3): preserve <a id="..."> anchors as ATX {#anchor} suffixes
    # TODO(R2.3): markdownify with heading_style="ATX" + convert=[...]
    raise NotImplementedError("html_to_markdown lands in R2.3 (PR #20)")
