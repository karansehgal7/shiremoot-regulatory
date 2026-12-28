"""R4 runner tests: retriever-agnostic evaluation + R3 adapter."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from shiremoot_regulatory.evaluation.benchmark import BenchmarkQAPair, load_pairs
from shiremoot_regulatory.evaluation.runner import evaluate, make_r3_retriever
from tests.unit.test_evaluation._helpers import pair, target


def _oracle(pairs: list[BenchmarkQAPair]) -> dict[str, list[str]]:
    """Map each question to a perfect ranked list for its targets."""
    answers: dict[str, list[str]] = {}
    for p in pairs:
        answers[p.question] = [
            t.target_id if t.section is not None else f"{t.target_id}/1" for t in p.targets
        ]
    return answers


def test_oracle_retriever_scores_one_on_seed_set() -> None:
    seed = load_pairs()
    lookup = _oracle(seed)

    def retriever(question: str) -> Sequence[str]:
        return lookup[question]

    report = evaluate(retriever, seed)
    assert report.overall.ndcg == pytest.approx(1.0)
    assert report.overall.recall == pytest.approx(1.0)
    assert report.overall.forbidden_rate == 0.0
    assert report.n_negative_pairs == sum(p.is_negative for p in seed)
    assert set(report.by_tier) == {"CRITICAL", "MATERIAL", "MODERATE", "IMMATERIAL"}


def test_empty_retriever_scores_zero() -> None:
    report = evaluate(lambda _q: [], [pair("a"), pair("b", tier="MODERATE")])
    assert report.overall.ndcg == 0.0
    assert report.by_tier["MODERATE"].n_pairs == 1


def test_negatives_are_recorded_not_scored() -> None:
    negative = pair("n", targets=(), question_type="negative")
    report = evaluate(lambda _q: ["pra/ss1-23/v2023-05/P1.3"], [pair("a"), negative])
    assert report.overall.n_pairs == 1
    assert report.retrieved_for_negatives == {"n": ("pra/ss1-23/v2023-05/P1.3",)}


def test_r3_adapter_end_to_end() -> None:
    pytest.importorskip("faiss")
    from shiremoot_regulatory.normalize.section_ids import SectionedDocument
    from shiremoot_regulatory.retrieve import VectorStore, chunk_document
    from tests.unit.test_retrieve._fakes import HashEmbedder

    doc = SectionedDocument(
        source="pra",
        document="ss1-23",
        version="v2023-05",
        sections={
            "P1.3": "Risk-based model tiering should be used to prioritise validation.",
            "P4.5": "Periodic revalidation frequency consistent with the model tier.",
        },
        raw_markdown="",
        sha256="0" * 64,
    )
    embedder = HashEmbedder(dim=32)
    store = VectorStore(embedder)
    store.build(chunk_document(doc))

    retriever = make_r3_retriever(store, embedder, top_k=2)
    probe = pair(targets=(target(section="P1.3"),))
    report = evaluate(retriever, [probe], k=2)
    assert report.overall.n_pairs == 1
    assert report.overall.recall == 1.0  # both sections returned at k=2


def test_reports_render() -> None:
    from shiremoot_regulatory.evaluation.reports import format_markdown, report_to_dict

    report = evaluate(lambda _q: ["pra/ss1-23/v2023-05/P1.3"], [pair("a")])
    rendered = report_to_dict(report)
    assert rendered["overall"]["ndcg"] == 1.0
    table = format_markdown(report)
    assert "| overall | 1 | 1.000 |" in table
    assert "tier: CRITICAL" in table
