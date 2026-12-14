"""Shiremoot Regulatory — utils module.

Scope: Cross-cutting utilities — rate limiting, structured logging, reproducibility.

Populated at R-slice cross-cutting.

Submodules:
- rate_limit   : Token-bucket rate limiter for polite scraping (1 req/sec per host)
- logging      : Structured JSON-lines logging with correlation IDs
- reproducibility : Seed management and environment capture for runs
"""

from __future__ import annotations

__all__: list[str] = []
