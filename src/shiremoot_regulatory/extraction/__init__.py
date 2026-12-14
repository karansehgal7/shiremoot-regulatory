"""Shiremoot Regulatory — extraction module.

Scope: PDF and HTML extraction to normalised markdown with structural metadata preserved.

Populated at R-slice R2.

Submodules:
- pdf          : pdfplumber with OCR fallback for scanned EBA RTS documents
- html         : BeautifulSoup with markdownify for FCA Handbook and PRA Rulebook
- dedup        : Shingling and minhash near-duplicate removal for repeated boilerplate
"""

from __future__ import annotations

__all__: list[str] = []
