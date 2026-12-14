"""R1 corpus feasibility probe for shiremoot-regulatory.

Measures scraper surface for PRA/FCA/EBA/BoE sources by fetching three
representative test documents per source, recording response metadata
(status, content type, size, SHA-256 digest), and writing a per-source
feasibility report. This is the exploratory probe that precedes the full
R1 corpus harvester build.

The probe is deliberately minimal — no parsing, no normalisation, no
deduplication. Those are later R-slice responsibilities. The probe's job
is to answer, for each source: does the URL respond, what is the content
type, what is the response size, and what HTML/PDF structural quirks will
the full scraper need to handle.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import httpx

LOGGER = logging.getLogger(__name__)

USER_AGENT = (
    "shiremoot-regulatory-r1-feasibility/0.1 "
    "(+https://github.com/karansehgal7/shiremoot-regulatory; "
    "research corpus harvester)"
)

RATE_LIMIT_SECONDS = 1.0
REQUEST_TIMEOUT_SECONDS = 30.0


@dataclass(frozen=True)
class ProbeTarget:
    """One URL to probe, with the metadata needed to classify the response."""

    source: str  # one of: pra, fca, eba, boe
    slug: str  # stable short identifier for the document
    url: str
    expected_type: str  # one of: html, pdf

    def __post_init__(self) -> None:
        if self.source not in {"pra", "fca", "eba", "boe"}:
            raise ValueError(f"unknown source: {self.source}")
        if self.expected_type not in {"html", "pdf"}:
            raise ValueError(f"unknown expected_type: {self.expected_type}")


@dataclass
class ProbeResult:
    """Outcome of probing one ProbeTarget."""

    target: ProbeTarget
    success: bool
    status_code: Optional[int] = None
    content_type: Optional[str] = None
    content_length: Optional[int] = None
    sha256: Optional[str] = None
    saved_to: Optional[str] = None
    error: Optional[str] = None
    elapsed_seconds: Optional[float] = None
    timestamp_utc: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


def _save_response(content: bytes, target: ProbeTarget, output_root: Path) -> Path:
    """Write the response body to a predictable path and return it."""

    source_dir = output_root / target.source
    source_dir.mkdir(parents=True, exist_ok=True)
    suffix = ".pdf" if target.expected_type == "pdf" else ".html"
    out_path = source_dir / f"{target.slug}{suffix}"
    out_path.write_bytes(content)
    return out_path


def probe_one(
    target: ProbeTarget,
    output_root: Path,
    client: Optional[httpx.Client] = None,
) -> ProbeResult:
    """Probe a single ProbeTarget and return a ProbeResult."""

    owns_client = client is None
    if owns_client:
        client = httpx.Client(
            headers={"User-Agent": USER_AGENT},
            timeout=REQUEST_TIMEOUT_SECONDS,
            follow_redirects=True,
        )

    assert client is not None

    start = time.monotonic()
    try:
        response = client.get(target.url)
        elapsed = time.monotonic() - start
        if response.status_code >= 400:
            return ProbeResult(
                target=target,
                success=False,
                status_code=response.status_code,
                error=f"HTTP {response.status_code}",
                elapsed_seconds=elapsed,
            )
        body = response.content
        digest = hashlib.sha256(body).hexdigest()
        saved = _save_response(body, target, output_root)
        return ProbeResult(
            target=target,
            success=True,
            status_code=response.status_code,
            content_type=response.headers.get("content-type"),
            content_length=len(body),
            sha256=digest,
            saved_to=str(saved),
            elapsed_seconds=elapsed,
        )
    except Exception as exc:  # noqa: BLE001 — probe records all failures
        elapsed = time.monotonic() - start
        return ProbeResult(
            target=target,
            success=False,
            error=f"{type(exc).__name__}: {exc}",
            elapsed_seconds=elapsed,
        )
    finally:
        if owns_client:
            client.close()


def run_feasibility(
    targets: list[ProbeTarget],
    output_root: Path,
    rate_limit_seconds: float = RATE_LIMIT_SECONDS,
) -> list[ProbeResult]:
    """Probe every target in order, rate-limited per host."""

    output_root.mkdir(parents=True, exist_ok=True)
    results: list[ProbeResult] = []
    last_request_per_host: dict[str, float] = {}

    with httpx.Client(
        headers={"User-Agent": USER_AGENT},
        timeout=REQUEST_TIMEOUT_SECONDS,
        follow_redirects=True,
    ) as client:
        for target in targets:
            host = httpx.URL(target.url).host
            now = time.monotonic()
            last = last_request_per_host.get(host, 0.0)
            wait = last + rate_limit_seconds - now
            if wait > 0:
                time.sleep(wait)
            LOGGER.info("probing %s/%s: %s", target.source, target.slug, target.url)
            result = probe_one(target, output_root, client=client)
            last_request_per_host[host] = time.monotonic()
            results.append(result)
            LOGGER.info(
                "  -> success=%s status=%s type=%s size=%s",
                result.success,
                result.status_code,
                result.content_type,
                result.content_length,
            )
    return results


def write_manifest(results: list[ProbeResult], manifest_path: Path) -> None:
    """Write a JSON manifest capturing every probe result."""

    manifest = {
        "probe_version": "0.1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "n_targets": len(results),
        "n_success": sum(1 for r in results if r.success),
        "n_failure": sum(1 for r in results if not r.success),
        "results": [
            {
                "source": r.target.source,
                "slug": r.target.slug,
                "url": r.target.url,
                "expected_type": r.target.expected_type,
                "success": r.success,
                "status_code": r.status_code,
                "content_type": r.content_type,
                "content_length": r.content_length,
                "sha256": r.sha256,
                "saved_to": r.saved_to,
                "error": r.error,
                "elapsed_seconds": r.elapsed_seconds,
                "timestamp_utc": r.timestamp_utc,
            }
            for r in results
        ],
    }
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    manifest_path.write_text(json.dumps(manifest, indent=2))


def write_report(results: list[ProbeResult], report_path: Path) -> None:
    """Write a human-readable markdown report of the probe outcomes."""

    by_source: dict[str, list[ProbeResult]] = {}
    for r in results:
        by_source.setdefault(r.target.source, []).append(r)

    lines: list[str] = [
        "# R1 Corpus Feasibility Probe — Results",
        "",
        f"**Generated**: {datetime.now(timezone.utc).isoformat()}",
        f"**Total targets**: {len(results)}",
        f"**Successful**: {sum(1 for r in results if r.success)}",
        f"**Failed**: {sum(1 for r in results if not r.success)}",
        "",
        "## Per-source summary",
        "",
        "| Source | Targets | OK | Fail | Notes |",
        "|---|---|---|---|---|",
    ]
    for source in sorted(by_source):
        source_results = by_source[source]
        ok = sum(1 for r in source_results if r.success)
        fail = len(source_results) - ok
        notes = "all green" if fail == 0 else f"{fail} failure(s) — see detail below"
        lines.append(f"| {source.upper()} | {len(source_results)} | {ok} | {fail} | {notes} |")

    lines.extend(["", "## Per-target detail", ""])
    for source in sorted(by_source):
        lines.append(f"### {source.upper()}")
        lines.append("")
        for r in by_source[source]:
            status = "OK" if r.success else "FAIL"
            lines.append(f"- **{r.target.slug}** — {status}")
            lines.append(f"  - URL: `{r.target.url}`")
            lines.append(f"  - Expected type: {r.target.expected_type}")
            if r.success:
                lines.append(f"  - Status: {r.status_code}")
                lines.append(f"  - Content-Type: {r.content_type}")
                lines.append(f"  - Length: {r.content_length:,} bytes")
                lines.append(f"  - SHA-256: `{r.sha256}`")
                lines.append(f"  - Saved: `{r.saved_to}`")
                lines.append(f"  - Elapsed: {r.elapsed_seconds:.2f}s")
            else:
                lines.append(f"  - Error: {r.error}")
                if r.status_code:
                    lines.append(f"  - Status: {r.status_code}")
                if r.elapsed_seconds is not None:
                    lines.append(f"  - Elapsed: {r.elapsed_seconds:.2f}s")
            lines.append("")

    lines.extend(
        [
            "## Next R-slice actions",
            "",
            "- For each FAIL target: investigate the failure mode (404, redirect loop, "
            "WAF challenge, rate-limit lockout) and either swap the target URL or "
            "add targeted handling in the source's scraper.",
            "- For each OK HTML target: inspect the saved HTML to determine section-boundary "
            "markers for section-level chunking (R2 normalisation).",
            "- For each OK PDF target: inspect the saved PDF to determine whether pdfplumber "
            "text extraction is adequate or whether an OCR fallback is required for scanned "
            "pages (R2 normalisation).",
            "- Record source-specific quirks (consent cookies, JavaScript-rendered content, "
            "paywalls, API token requirements) in `docs/corpus_sources.md`.",
            "",
        ]
    )

    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text("\n".join(lines))
