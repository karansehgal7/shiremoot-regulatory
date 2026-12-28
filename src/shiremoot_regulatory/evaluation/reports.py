"""
reports.py
==========

R4 scope: turn a :class:`~shiremoot_regulatory.evaluation.runner.BenchmarkReport`
into a JSON-serialisable dict and a Markdown summary table, so R3, R5 and R8
runs can be committed side by side under ``docs/`` or attached to a PR.

Weights & Biases logging is deferred to the first GPU training run.  # TODO(R5)
"""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from shiremoot_regulatory.evaluation.metrics import AggregateScore
from shiremoot_regulatory.evaluation.runner import BenchmarkReport


def report_to_dict(report: BenchmarkReport) -> dict[str, Any]:
    """JSON-serialisable form of a report (pair scores included)."""
    return {
        "k": report.k,
        "overall": asdict(report.overall),
        "by_tier": {k: asdict(v) for k, v in report.by_tier.items()},
        "by_jurisdiction": {k: asdict(v) for k, v in report.by_jurisdiction.items()},
        "by_question_type": {k: asdict(v) for k, v in report.by_question_type.items()},
        "pair_scores": [asdict(s) for s in report.pair_scores],
        "n_negative_pairs": report.n_negative_pairs,
        "retrieved_for_negatives": {k: list(v) for k, v in report.retrieved_for_negatives.items()},
    }


def _row(name: str, agg: AggregateScore) -> str:
    forbidden = "-" if agg.forbidden_rate is None else f"{agg.forbidden_rate:.3f}"
    return (
        f"| {name} | {agg.n_pairs} | {agg.ndcg:.3f} | {agg.recall:.3f} | "
        f"{agg.mrr:.3f} | {forbidden} |"
    )


def format_markdown(report: BenchmarkReport, title: str = "Retrieval benchmark") -> str:
    """Markdown table: overall, then per tier, per jurisdiction, per question type."""
    header = (
        f"| slice | n | nDCG@{report.k} | recall@{report.k} | MRR | forbidden rate |\n"
        "|---|---|---|---|---|---|"
    )
    lines = [f"## {title}", "", header, _row("overall", report.overall)]
    for prefix, groups in (
        ("tier", report.by_tier),
        ("jurisdiction", report.by_jurisdiction),
        ("type", report.by_question_type),
    ):
        lines.extend(_row(f"{prefix}: {name}", agg) for name, agg in groups.items())
    lines.append("")
    lines.append(f"Negative (unanswerable) pairs not scored: {report.n_negative_pairs}")
    return "\n".join(lines) + "\n"
