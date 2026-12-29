"""CLI shim that runs R2.7's end-to-end corpus pipeline against the live URLs.

Usage:
    python scripts/harvest_corpus.py [--output-dir PATH] [--corpus-version LABEL]

What it does:
    1. Imports :data:`CORPUS_DOCUMENT_TARGETS` (the 9 canonical PRA/FCA/EBA/BoE
       documents as of R1 touch extended).
    2. Invokes :func:`shiremoot_regulatory.normalize.pipeline.run_corpus` with an
       :class:`HttpxHarvester` configured with a 1 second rate limit between
       fetches (polite to regulators). Cached raw files are reused via SHA — a
       re-run against an already-populated ``raw/`` cache incurs no network
       traffic.
    3. Writes ``manifest.json`` atomically to the output directory and prints a
       summary of documents harvested + any per-document errors recorded.

Cold run (empty cache) is subject to:
    * PRA / FCA rate limiting — pacing is 1 s between fetches by default.
    * URL drift — regulators restructure URLs periodically. Drifts manifest as
      ``ManifestError(stage="fetch")`` entries in the manifest; the pipeline
      never aborts on per-document failures.
    * PDF parsing time — large supervisory statements (SS1/23, SS2/19,
      IRRBB-CSRBB) take tens of seconds each through pdfplumber. A full cold
      run across the 9 targets typically takes 5-20 minutes end-to-end.

Rerun this script after patching any drifted URL in
``src/shiremoot_regulatory/normalize/pipeline.py:CORPUS_DOCUMENT_TARGETS``.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from shiremoot_regulatory.normalize.pipeline import (
    CORPUS_DOCUMENT_TARGETS,
    HttpxHarvester,
    run_corpus,
)


def _default_output_dir() -> Path:
    """Default to ``data/corpus-YYYY-MM/`` under the repo root (parent of scripts/)."""
    from datetime import datetime, timezone

    now = datetime.now(timezone.utc)
    stamp = f"{now.year:04d}-{now.month:02d}"
    repo_root = Path(__file__).resolve().parent.parent
    return repo_root / "data" / f"corpus-{stamp}"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="Directory to hold manifest.json and the raw/ cache. "
        "Defaults to data/corpus-YYYY-MM/ under the repo root.",
    )
    parser.add_argument(
        "--corpus-version",
        type=str,
        default=None,
        help="Override the default YYYY-MM corpus_version label (used by replay tooling).",
    )
    parser.add_argument(
        "--rate-limit-seconds",
        type=float,
        default=1.0,
        help="Seconds to wait between fetches (default 1.0). Lower at your own risk.",
    )
    parser.add_argument(
        "--timeout-seconds",
        type=float,
        default=30.0,
        help="Per-request timeout in seconds (default 30.0).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug-level logging (prints fetch URL + cache hits).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger("harvest_corpus")

    output_dir: Path = args.output_dir if args.output_dir is not None else _default_output_dir()
    output_dir.mkdir(parents=True, exist_ok=True)

    logger.info("Harvesting %d corpus documents into %s", len(CORPUS_DOCUMENT_TARGETS), output_dir)
    harvester = HttpxHarvester(
        rate_limit_seconds=args.rate_limit_seconds, timeout_seconds=args.timeout_seconds
    )
    result = run_corpus(
        targets=CORPUS_DOCUMENT_TARGETS,
        harvester=harvester,
        output_dir=output_dir,
        corpus_version=args.corpus_version,
    )

    manifest = result.manifest
    print(f"\nHarvest complete: corpus_version={manifest.corpus_version}")
    print(f"  Documents: {len(manifest.documents)}")
    print(f"  Dedup clusters: {len(manifest.dedup_clusters)}")
    print(f"  Errors: {len(manifest.errors)}")
    print(f"  Manifest path: {result.manifest_path}")
    if manifest.errors:
        print("\nPer-document errors (pipeline never aborts on these):")
        for err in manifest.errors:
            print(f"  {err.target}/{err.stage}: {err.message}")
    return 0 if not manifest.errors else 1


if __name__ == "__main__":
    sys.exit(main())
