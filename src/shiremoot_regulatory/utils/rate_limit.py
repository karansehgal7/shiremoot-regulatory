"""Shiremoot Regulatory — utils.rate_limit.

Token-bucket rate limiter for polite scraping (1 req/sec per host).

Populated at R-slice cross-cutting. See docs/research_scope.md for the
scope boundary and docs/reward_design.md (for rewards submodules) or
docs/corpus_sources.md (for corpora/extraction submodules).
"""

from __future__ import annotations

__all__: list[str] = []

# TODO(cross-cutting): populate at R-slice cross-cutting.
