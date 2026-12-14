"""CLI entry point to run the R1 corpus feasibility probe.

Usage:
    python scripts/run_r1_feasibility.py [--output-root PATH]

By default, writes to r1_feasibility/ in the repository root with:
    r1_feasibility/
    ├── pra/
    │   ├── ss1-23-model-risk.pdf
    │   └── ...
    ├── fca/...
    ├── eba/...
    ├── boe/...
    ├── manifest.json
    └── report.md
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from shiremoot_regulatory.corpora.feasibility import run_feasibility, write_manifest, write_report
from shiremoot_regulatory.corpora.r1_targets import TARGETS


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the R1 corpus feasibility probe.")
    parser.add_argument(
        "--output-root",
        type=Path,
        default=Path("r1_feasibility"),
        help="Directory to write per-source response files, manifest.json and report.md into.",
    )
    parser.add_argument(
        "--rate-limit",
        type=float,
        default=1.0,
        help="Minimum seconds between requests to the same host (default 1.0).",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Verbose logging.",
    )
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    print(f"Probing {len(TARGETS)} targets into {args.output_root}/")
    results = run_feasibility(TARGETS, args.output_root, rate_limit_seconds=args.rate_limit)

    write_manifest(results, args.output_root / "manifest.json")
    write_report(results, args.output_root / "report.md")

    n_ok = sum(1 for r in results if r.success)
    n_fail = len(results) - n_ok
    print(f"Done: {n_ok}/{len(results)} successful, {n_fail} failed.")
    print(f"Manifest: {args.output_root / 'manifest.json'}")
    print(f"Report:   {args.output_root / 'report.md'}")
    return 0 if n_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
