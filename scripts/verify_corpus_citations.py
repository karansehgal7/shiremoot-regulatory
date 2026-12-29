"""CLI shim that flips R4 benchmark pairs from source-anchored to corpus-verified.

Usage:
    python scripts/verify_corpus_citations.py \\
        --manifest data/corpus-YYYY-MM/manifest.json \\
        --benchmark data/benchmark/r4_seed_qa_pairs.json \\
        [--dry-run]

What it does:
    1. Re-runs R2.7's :func:`shiremoot_regulatory.normalize.pipeline.run_corpus`
       against the cached raw files under ``<manifest-parent>/raw/`` (no network
       fetches — the harvester hits its SHA cache for every already-downloaded
       document). This reconstructs the in-memory ``sectioned_documents`` dict
       keyed by ``target_id``.
    2. Loads the benchmark seed set and verifies every pair's evidence phrase
       against its target section's body text (NFKC Unicode + ligature + dash
       normalisation + whitespace collapse + case-fold + substring match).
    3. Prints a summary to stdout.
    4. Unless ``--dry-run`` is set, rewrites the benchmark JSON in place with
       ``verification_status`` flipped from ``source-anchored`` to
       ``corpus-verified`` for every pair whose targets all matched.

The harvest producing ``manifest.json`` + the ``raw/`` cache is a prerequisite
— run ``python scripts/harvest_corpus.py`` first if ``data/corpus-YYYY-MM/`` is
missing or stale.
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from shiremoot_regulatory.evaluation.corpus_verification import (
    format_summary,
    verify_benchmark_against_corpus,
)
from shiremoot_regulatory.normalize.pipeline import (
    CORPUS_DOCUMENT_TARGETS,
    HttpxHarvester,
    run_corpus,
)


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.strip().splitlines()[0])
    parser.add_argument(
        "--manifest",
        type=Path,
        required=True,
        help="Path to the manifest.json produced by R2.7's run_corpus. The parent "
        "directory holds the raw/ cache of fetched PDFs/HTML that the pipeline "
        "replays against.",
    )
    parser.add_argument(
        "--benchmark",
        type=Path,
        required=True,
        help="Path to the R4 benchmark JSON (data/benchmark/r4_seed_qa_pairs.json).",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only print the verification summary; do not rewrite the benchmark file.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug-level logging from the pipeline.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    logger = logging.getLogger("verify_corpus_citations")

    manifest_path: Path = args.manifest
    if not manifest_path.exists():
        logger.error("Manifest not found: %s", manifest_path)
        logger.error("Run `python scripts/harvest_corpus.py` first to produce it.")
        return 2

    benchmark_path: Path = args.benchmark
    if not benchmark_path.exists():
        logger.error("Benchmark not found: %s", benchmark_path)
        return 2

    output_dir = manifest_path.parent
    logger.info("Replaying R2.7 pipeline against cache at %s", output_dir / "raw")
    pipeline_result = run_corpus(
        targets=CORPUS_DOCUMENT_TARGETS,
        harvester=HttpxHarvester(),
        output_dir=output_dir,
        write_manifest=False,  # we do not rewrite the manifest on verification runs
    )
    sectioned = pipeline_result.sectioned_documents
    logger.info("Pipeline replay produced %d sectioned documents", len(sectioned))
    if pipeline_result.manifest.errors:
        logger.warning(
            "Pipeline recorded %d errors during replay:", len(pipeline_result.manifest.errors)
        )
        for err in pipeline_result.manifest.errors:
            logger.warning("  %s/%s: %s", err.target, err.stage, err.message)

    write_path = None if args.dry_run else benchmark_path
    report = verify_benchmark_against_corpus(
        benchmark_path=benchmark_path,
        sectioned_documents=sectioned,
        write_path=write_path,
    )

    print(format_summary(report))
    if args.dry_run:
        print("\n(dry run — benchmark file not modified)")
    else:
        print(f"\nBenchmark file updated in place: {benchmark_path}")
    return 0 if report.failed_count == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
