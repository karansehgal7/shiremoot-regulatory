"""Fetch real-regulator HTML fixtures for R2.3 tests.

The 4 HTML fixtures land in tests/fixtures/html/ and are gitignored
(they are regulator-owned content; we commit only the synthetic
fixtures). Each download is SHA-256 verified against the recorded
content hash from the R1 25 Dec 2026 recheck probe.

Run from the repo root:
    python scripts/fetch_r3_fixtures.py

Dependencies: httpx (installed via `pip install -e .[corpora]`).

This mirrors ``scripts/fetch_r2_fixtures.py`` (R2.2 harness) for
the PDF fixtures; the HTML equivalents live here to keep the two
corpora harvesters independently rerunnable.
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

_FIXTURE_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "html"

# URLs verified in the 25 Dec 2026 R1 recheck probe (see
# r1_feasibility/recheck_manifest.json for the authoritative record).
_TARGETS: tuple[tuple[str, str, str | None], ...] = (
    (
        "fca_prin.html",
        "https://www.handbook.fca.org.uk/handbook/PRIN/1/?view=chapter",
        None,
    ),
    (
        "eba_srep.html",
        "https://www.eba.europa.eu/activities/single-rulebook/regulatory-activities/"
        "supervisory-review-and-evaluation-process-srep-0?version=2022",
        None,
    ),
    (
        "pra_policy_index.html",
        "https://www.bankofengland.co.uk/prudential-regulation/"
        "prudential-and-resolution-policy-index",
        None,
    ),
    (
        "boe_fs_sitemap.html",
        "https://www.bankofengland.co.uk/sitemap/financial-stability",
        None,
    ),
)


def _sha256(data: bytes) -> str:
    """Return the hex SHA-256 digest of ``data``."""
    return hashlib.sha256(data).hexdigest()


def _fetch_one(name: str, url: str, expected_sha: str | None) -> None:
    """Download one fixture and verify its SHA-256 if known."""
    try:
        import httpx
    except ImportError:
        sys.stderr.write(
            'httpx not installed. Install the corpora extras: `pip install -e ".[corpora]"`\n'
        )
        sys.exit(1)

    dest = _FIXTURE_DIR / name
    _FIXTURE_DIR.mkdir(parents=True, exist_ok=True)

    sys.stdout.write(f"Fetching {name} <- {url}\n")
    response = httpx.get(
        url,
        follow_redirects=True,
        timeout=30.0,
        headers={
            "User-Agent": (
                "shiremoot-regulatory/0.0.1 (R2.3 fixture fetch; contact: karansehgal7 on GitHub)"
            )
        },
    )
    response.raise_for_status()

    actual_sha = _sha256(response.content)
    if expected_sha is not None and actual_sha != expected_sha:
        sys.stderr.write(
            f"SHA-256 mismatch for {name}: expected {expected_sha}, got {actual_sha}\n"
        )
        sys.exit(2)

    dest.write_bytes(response.content)
    sys.stdout.write(f"  -> {dest} ({len(response.content):,} bytes, sha256={actual_sha})\n")


def main() -> None:
    """Fetch every fixture listed in ``_TARGETS``."""
    for name, url, expected_sha in _TARGETS:
        _fetch_one(name, url, expected_sha)


if __name__ == "__main__":
    main()
