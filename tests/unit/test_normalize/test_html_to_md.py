"""R2.3 HTML→Markdown smoke-test placeholders. All xfail until R2.3 ships."""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.html_to_md import (
    BOILERPLATE_SELECTORS,
    html_to_markdown,
)


def test_boilerplate_selectors_cover_all_four_regulators() -> None:
    """Scaffold-level invariant: every ALLOWED_SOURCES regulator has a rule."""
    assert set(BOILERPLATE_SELECTORS.keys()) == {"pra", "fca", "eba", "boe"}


@pytest.mark.xfail(reason="html_to_markdown lands in R2.3 (PR #20)", strict=True)
def test_html_to_markdown_api_shape() -> None:
    html = b"<html><body><nav>skip</nav><h1>Hello</h1><p>Body.</p></body></html>"
    result = html_to_markdown(html, source_slug="fca")
    assert "# Hello" in result.markdown
    assert "skip" not in result.markdown
