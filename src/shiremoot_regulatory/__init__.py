"""Shiremoot Regulatory — second sub-product of the Shiremoot family.

Deduplicated regulatory RAG with tier-aware audit-invariant reward GRPO over the
Prudential Regulation Authority, Financial Conduct Authority, European Banking
Authority, and Bank of England regulatory corpora.

This package is the second sub-product of the Shiremoot research programme.
See the Shiremoot family landing page at
https://github.com/karansehgal7/shiremoot for programme context, and
docs/naming_conventions.md for why we say sub-product rather than Pillar B.

Module status: Priority #4 scaffold commit. The seven submodules below are
namespace-reserved; each is populated at the R-slice listed in its own
module docstring.

- corpora      : R1 — per-source regulatory corpus harvesters
- extraction   : R2 — PDF and HTML to markdown normalisation
- retrieval    : R3 — dense RAG baseline with MMR reranker
- memo         : R7 — MeMo research comparator arm, pinned at
                 arunv3rma/MeMo @ a679d322. See docs/memo_scan_landed.md.
- rewards      : R6 — tier-aware audit-invariant reward functions
- training     : R5-R8 — GRPO training loop wrappers around HF TRL + vLLM
- evaluation   : R4 — benchmark construction and metric aggregation
- utils        : cross-cutting rate limiting, logging, reproducibility

Author: Karan Sehgal, Kent Business School (alumnus), University of Kent.
"""

from __future__ import annotations

__version__: str = "0.0.2.dev0"
__author__: str = "Karan Sehgal"
__email__: str = "K.Sehgal@kent.ac.uk"
__all__: list[str] = ["__author__", "__email__", "__version__"]
