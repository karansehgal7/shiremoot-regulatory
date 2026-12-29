"""Shiremoot Regulatory — evaluation module.

Scope: benchmark schema + loader + splits, hierarchical retrieval metrics,
a retriever-agnostic runner, result reports, and the LLM-assisted expansion
protocol with a human-review gate.

Populated at R-slice R4. Generation metrics (faithfulness, citation accuracy)
land with R5.

Submodules:
- benchmark    : QA-pair schema, validator, JSON loader/dumper, train/val/test splits
- metrics      : nDCG@k / recall@k / MRR with hierarchical partial credit; forbidden rate
- runner       : evaluate(retriever, pairs) + R3 dense-RAG adapter
- reports      : JSON and Markdown report rendering
- expansion    : LLM expansion operators, prompts and review gate
"""

from __future__ import annotations

from shiremoot_regulatory.evaluation.benchmark import (
    DEFAULT_SEED_PATH,
    BenchmarkQAPair,
    BenchmarkValidationError,
    GroundTruthTarget,
    dump_pairs,
    load_pairs,
    split_pairs,
    validate_pairs,
)
from shiremoot_regulatory.evaluation.corpus_verification import (
    PairVerification,
    TargetVerification,
    VerificationOutcome,
    VerificationReport,
    apply_verifications,
    candidate_section_paths,
    evidence_matches_section,
    format_summary,
    normalize_for_match,
    verify_benchmark_against_corpus,
    verify_pair,
    verify_pairs,
    verify_target,
)
from shiremoot_regulatory.evaluation.metrics import (
    ANCESTOR_GAIN,
    AggregateScore,
    PairScore,
    aggregate,
    relevance_gain,
    score_pair,
    to_section_ids,
)
from shiremoot_regulatory.evaluation.reports import format_markdown, report_to_dict
from shiremoot_regulatory.evaluation.runner import (
    BenchmarkReport,
    Retriever,
    evaluate,
    make_r3_retriever,
)

__all__: list[str] = [
    "ANCESTOR_GAIN",
    "DEFAULT_SEED_PATH",
    "AggregateScore",
    "BenchmarkQAPair",
    "BenchmarkReport",
    "BenchmarkValidationError",
    "GroundTruthTarget",
    "PairScore",
    "PairVerification",
    "Retriever",
    "TargetVerification",
    "VerificationOutcome",
    "VerificationReport",
    "aggregate",
    "apply_verifications",
    "candidate_section_paths",
    "dump_pairs",
    "evaluate",
    "evidence_matches_section",
    "format_markdown",
    "format_summary",
    "load_pairs",
    "make_r3_retriever",
    "normalize_for_match",
    "relevance_gain",
    "report_to_dict",
    "score_pair",
    "split_pairs",
    "to_section_ids",
    "validate_pairs",
    "verify_benchmark_against_corpus",
    "verify_pair",
    "verify_pairs",
    "verify_target",
]
