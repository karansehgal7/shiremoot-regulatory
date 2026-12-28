"""
expansion.py
============

R4 scope: LLM-assisted expansion of the hand-authored seed set, with a
human-review gate. This module ships the protocol; generated candidates
are not part of the R4 seed file.

Four operators, each grounded in a seed pair so every candidate inherits
verified targets instead of inventing new ones:

* ``paraphrase``      — same targets, new surface wording (tests lexical
                         robustness; the cheapest and safest operator)
* ``hard-negative``   — rewrite the question so the answer lives in a
                         document that is NOT in the corpus; targets
                         become empty, ``question_type="negative"``
* ``collision``       — rewrite so the question shares vocabulary with a
                         distractor document (e.g. FG22/5 for an FG23/5
                         seed); the distractor becomes a forbidden document
* ``temporal``        — ask about currency/validity of the seed's document
                         version (withdrawn, superseded, effective dates)

Review policy: every CRITICAL candidate and every collision or negative
candidate is reviewed in full; the rest go through a seeded random audit
at :data:`AUDIT_RATE`. If the audit rejects more than
:data:`AUDIT_REJECT_THRESHOLD` of its sample, the whole batch is reviewed.
"""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import replace
from typing import Final, Protocol

from shiremoot_regulatory.evaluation.benchmark import BenchmarkQAPair

OPERATORS: Final[tuple[str, ...]] = ("paraphrase", "hard-negative", "collision", "temporal")

#: Share of non-mandatory candidates sampled for human audit.
AUDIT_RATE: Final[float] = 0.2

#: Audit rejection share above which the whole batch is escalated to full review.
AUDIT_REJECT_THRESHOLD: Final[float] = 0.1

_OPERATOR_INSTRUCTIONS: Final[dict[str, str]] = {
    "paraphrase": (
        "Rewrite the question with different wording and sentence structure. "
        "The answer and the cited sections must stay exactly the same. Do not "
        "add facts that are not in the reference answer."
    ),
    "hard-negative": (
        "Write a question on a closely related regulatory topic whose answer is "
        "NOT contained in any document listed under CORPUS. Reuse vocabulary "
        "from the seed so a retriever is tempted by it. Name the real source of "
        "the answer in a NOTE line."
    ),
    "collision": (
        "Rewrite the question so it shares key terms with the DISTRACTOR "
        "document while its answer still comes only from the seed's cited "
        "sections. State in a NOTE line which terms create the collision."
    ),
    "temporal": (
        "Write a question about whether the seed's document version is still in "
        "force, when it took effect, or what superseded it. Flag any fact that "
        "is not stated in the cited text in a NOTE line."
    ),
}


class CandidateGenerator(Protocol):
    """Anything that turns a prompt into raw model text (an LLM client, a stub)."""

    def generate(self, prompt: str) -> str: ...


def build_expansion_prompt(
    seed: BenchmarkQAPair,
    operator: str,
    corpus_documents: Sequence[str],
    distractor: str | None = None,
) -> str:
    """Deterministic prompt for one seed and one operator."""
    if operator not in _OPERATOR_INSTRUCTIONS:
        raise ValueError(f"unknown operator {operator!r}; expected one of {OPERATORS}")
    if operator == "collision" and not distractor:
        raise ValueError("collision operator requires a distractor document")

    cited = "\n".join(f"- {t.target_id}: {t.evidence}" for t in seed.targets) or "- (none)"
    lines = [
        "You are expanding a UK/EU regulatory retrieval benchmark.",
        f"OPERATOR: {operator}",
        f"INSTRUCTION: {_OPERATOR_INSTRUCTIONS[operator]}",
        f"SEED QUESTION: {seed.question}",
        f"REFERENCE ANSWER: {seed.answer}",
        "CITED SECTIONS (id: evidence):",
        cited,
        "CORPUS: " + ", ".join(sorted(corpus_documents)),
    ]
    if distractor:
        lines.append(f"DISTRACTOR: {distractor}")
    lines.append("Return exactly two lines: QUESTION: <text> and NOTE: <text>.")
    return "\n".join(lines)


def parse_generation(raw: str) -> tuple[str, str]:
    """Extract (question, note) from a ``QUESTION:`` / ``NOTE:`` reply."""
    question = ""
    note = ""
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.upper().startswith("QUESTION:"):
            question = stripped.split(":", 1)[1].strip()
        elif stripped.upper().startswith("NOTE:"):
            note = stripped.split(":", 1)[1].strip()
    if not question:
        raise ValueError("generation has no QUESTION: line")
    return question, note


def make_candidate(
    seed: BenchmarkQAPair,
    operator: str,
    question: str,
    note: str,
    index: int,
    distractor: str | None = None,
) -> BenchmarkQAPair:
    """Derive an ``llm-candidate`` pair from a seed; targets are inherited, never invented."""
    qa_id = f"{seed.qa_id}-x{operator[:3]}{index:02d}"
    notes = f"expanded from {seed.qa_id} via {operator}. {note}".strip()
    if operator == "hard-negative":
        return replace(
            seed,
            qa_id=qa_id,
            question=question,
            answer="Not answerable from the corpus; the system should abstain.",
            question_type="negative",
            targets=(),
            forbidden_documents=(),
            verification_status="llm-candidate",
            notes=notes,
        )
    forbidden = seed.forbidden_documents
    question_type = seed.question_type
    if operator == "collision" and distractor:
        forbidden = tuple(sorted({*forbidden, distractor}))
        question_type = "collision"
    if operator == "temporal":
        question_type = "temporal-validity"
    return replace(
        seed,
        qa_id=qa_id,
        question=question,
        question_type=question_type,
        forbidden_documents=forbidden,
        verification_status="llm-candidate",
        notes=notes,
    )


def requires_full_review(candidate: BenchmarkQAPair) -> bool:
    """CRITICAL, collision and negative candidates are always human-reviewed."""
    return candidate.tier == "CRITICAL" or candidate.question_type in {"collision", "negative"}


def audit_sample(
    candidates: Sequence[BenchmarkQAPair], rate: float = AUDIT_RATE, seed: int = 20261228
) -> list[BenchmarkQAPair]:
    """Seeded random sample (at least one) of the candidates that skip full review."""
    if not 0.0 < rate <= 1.0:
        raise ValueError(f"rate must be in (0, 1]; got {rate}")
    pool = [c for c in candidates if not requires_full_review(c)]
    if not pool:
        return []
    size = max(1, round(len(pool) * rate))
    return random.Random(seed).sample(pool, size)


def batch_needs_escalation(n_audited: int, n_rejected: int) -> bool:
    """True when the audit rejection share exceeds :data:`AUDIT_REJECT_THRESHOLD`."""
    if n_audited <= 0:
        return False
    return n_rejected / n_audited > AUDIT_REJECT_THRESHOLD
