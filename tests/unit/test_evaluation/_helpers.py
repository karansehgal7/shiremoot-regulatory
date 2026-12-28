"""Shared builders for R4 benchmark tests."""

from __future__ import annotations

from shiremoot_regulatory.evaluation.benchmark import BenchmarkQAPair, GroundTruthTarget


def target(
    section: str | None = "P1.3",
    source: str = "pra",
    document: str = "ss1-23",
    version: str = "v2023-05",
    evidence: str = "anchor phrase",
) -> GroundTruthTarget:
    return GroundTruthTarget(
        source=source, document=document, version=version, section=section, evidence=evidence
    )


def pair(
    qa_id: str = "t-001",
    targets: tuple[GroundTruthTarget, ...] | None = None,
    tier: str = "CRITICAL",
    jurisdiction: str = "uk-pra",
    question_type: str = "factual",
    forbidden: tuple[str, ...] = (),
) -> BenchmarkQAPair:
    return BenchmarkQAPair(
        qa_id=qa_id,
        question="What is the question?",
        answer="The answer.",
        tier=tier,
        jurisdiction=jurisdiction,
        question_type=question_type,
        difficulty="easy",
        targets=(target(),) if targets is None else targets,
        forbidden_documents=forbidden,
    )
