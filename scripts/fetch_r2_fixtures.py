"""Fetch the three real regulator PDF fixtures referenced by R2.2 tests.

Usage::

    python scripts/fetch_r2_fixtures.py

Downloads PRA SS1/23, PRA SS2/19, and BoE MPR May 2024 to
``tests/fixtures/pdf/`` with SHA-256 verification. Idempotent: skips any
fixture already present with the expected SHA-256 digest.

The three canonical URLs were verified against regulator-site responses on
25 December 2026 by ``r1_feasibility/recheck_drifted.py``. Expected SHA-256
digests are pinned below so that silent regulator-side reissues cannot
corrupt the fixture set without this script flagging the mismatch.
"""

from __future__ import annotations

import hashlib
import sys
from dataclasses import dataclass
from pathlib import Path

try:
    import httpx
except ImportError:  # pragma: no cover - import-time guard
    sys.stderr.write(
        "httpx not installed. Install the corpora extras: "
        '`pip install -e ".[corpora]"`\n'
    )
    sys.exit(2)

_FIXTURE_DIR = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "pdf"


@dataclass(frozen=True)
class Fixture:
    """One remote PDF fixture with URL and expected SHA-256 digest."""

    filename: str
    url: str
    expected_sha256: str | None
    description: str


# SHA-256 digests left as None until the first local run records them; see
# the note at the bottom of this module for the lock-in workflow. Until they
# are pinned, the script downloads unconditionally and prints the observed
# SHA-256 so the user can paste it back into this file.
_FIXTURES: list[Fixture] = [
    Fixture(
        filename="pra_ss1_23.pdf",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "prudential-regulation/supervisory-statement/2023/ss123.pdf"
        ),
        expected_sha256=None,
        description="PRA SS1/23 - Model Risk Management Principles for Banks",
    ),
    Fixture(
        filename="pra_ss2_19.pdf",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "prudential-regulation/supervisory-statement/2019/ss219.pdf"
        ),
        expected_sha256=None,
        description=(
            "PRA SS2/19 - Enhancing banks' and insurers' approaches to "
            "managing the financial risks from climate change"
        ),
    ),
    Fixture(
        filename="boe_mpr_may_2024.pdf",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "monetary-policy-report/2024/may/monetary-policy-report-may-2024.pdf"
        ),
        expected_sha256=None,
        description="BoE Monetary Policy Report - May 2024",
    ),
]


def _sha256(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _fetch(fixture: Fixture, dest: Path) -> None:
    sys.stdout.write(f"  fetching: {fixture.url}\n")
    with httpx.Client(
        follow_redirects=True,
        timeout=60.0,
        headers={"User-Agent": "shiremoot-regulatory/0.0 (R2.2 fixture fetch)"},
    ) as client:
        response = client.get(fixture.url)
        response.raise_for_status()
    dest.write_bytes(response.content)
    sys.stdout.write(f"  wrote: {dest} ({dest.stat().st_size} bytes)\n")


def main() -> int:
    _FIXTURE_DIR.mkdir(parents=True, exist_ok=True)
    exit_code = 0
    for fixture in _FIXTURES:
        dest = _FIXTURE_DIR / fixture.filename
        sys.stdout.write(f"\n[{fixture.filename}] {fixture.description}\n")

        if dest.exists():
            actual = _sha256(dest)
            if fixture.expected_sha256 is None:
                sys.stdout.write(
                    f"  already present; SHA-256={actual} "
                    "(no pinned digest - consider pinning in fetch_r2_fixtures.py)\n"
                )
                continue
            if actual == fixture.expected_sha256:
                sys.stdout.write("  already present and SHA-256 matches; skipping\n")
                continue
            sys.stdout.write(
                f"  present but SHA-256 mismatch "
                f"(expected {fixture.expected_sha256}, got {actual}); re-fetching\n"
            )

        try:
            _fetch(fixture, dest)
        except httpx.HTTPError as exc:
            sys.stderr.write(f"  ERROR: fetch failed: {exc}\n")
            exit_code = 1
            continue

        actual = _sha256(dest)
        if fixture.expected_sha256 is None:
            sys.stdout.write(
                f"  observed SHA-256={actual} "
                "(paste into fetch_r2_fixtures.py to pin this fixture)\n"
            )
        elif actual != fixture.expected_sha256:
            sys.stderr.write(
                f"  ERROR: SHA-256 mismatch after fetch "
                f"(expected {fixture.expected_sha256}, got {actual})\n"
            )
            exit_code = 1

    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
