"""R2.2 PDF→Markdown smoke-test placeholders. All xfail until R2.2 ships."""

from __future__ import annotations

import pytest

from shiremoot_regulatory.normalize.pdf_to_md import pdf_to_markdown


@pytest.mark.xfail(reason="pdf_to_markdown lands in R2.2 (PR #19)", strict=True)
def test_pdf_to_markdown_api_shape() -> None:
    """Shape contract — real fixtures land with R2.2 against PRA SS1/23 PDF."""
    result = pdf_to_markdown("tests/fixtures/pdf/sample.pdf")
    assert isinstance(result.markdown, str)
    assert result.page_count > 0
    assert result.extracted_chars > 0
