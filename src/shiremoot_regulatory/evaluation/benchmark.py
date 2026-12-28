"""
benchmark.py
============

R4 scope: the benchmark QA-pair schema, its validator, the JSON
loader/dumper for the hand-authored seed set, and deterministic
tier-stratified train/val/test splits.

Every non-negative pair carries one or more :class:`GroundTruthTarget`
objects. A target names a location in the R1 corpus at one of two
granularities:

* **section-level** — ``section`` is a dot-notation path (``"P1.3"``,
  ``"B"``, ``"4.13"``). A retrieved section matches if it is the same
  section or a descendant of it; an ancestor earns partial credit
  (see :mod:`shiremoot_regulatory.evaluation.metrics`).
* **document-level** — ``section`` is ``None``. Any section of the
  document matches. Used only where the primary source could be
  verified at document level but not at section level (EBA GL/2022/14,
  front-matter facts such as effective dates).

Each target also carries ``evidence``: a short anchor phrase taken from
the primary source text. Until ``section_ids.parse()`` lands and the
corpus is section-indexed, seed pairs are ``"source-anchored"``; the
verification script flips them to ``"corpus-verified"`` once each
evidence phrase is found inside its target section.

Section-path conventions (the acceptance contract for the R2.3
``parse()`` grammars — see ``docs/r4_benchmark_design.md`` §4):

* PRA SS1/23 — chapter paragraphs ``"1.2"``; principles ``"P1"``,
  sub-principles ``"P1.3"``, lettered items ``"P1.3.c"``. The ``P``
  prefix is load-bearing: Introduction ¶1.2 (scope) and Principle 1.2
  (model inventory) would otherwise share the id ``1.2``.
* FCA FG23/5 — Part letter, then paragraph (``"B"``, ``"A.1.1"``,
  ``"C.3.4"``).
* FCA FG22/5 — chapter ``"7"`` or chapter.paragraph ``"4.13"``.
* FCA PRIN — Handbook section ``"2.1"`` / provision ``"2.1.1"``;
  Consumer Duty chapter ``"2A.1"``.
* BoE MPR — ``"MPS"`` (Monetary Policy Summary) or chapter ``"1"``.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Final

from shiremoot_regulatory.normalize.section_ids import (
    ALLOWED_SOURCES,
    KNOWN_DOCUMENT_SLUGS,
    VERSION_RE,
    SectionId,
    validate_schema,
)

TIERS: Final[frozenset[str]] = frozenset({"CRITICAL", "MATERIAL", "MODERATE", "IMMATERIAL"})

#: Jurisdiction tags mirror ``metadata.JURISDICTION_BY_SOURCE`` plus
#: ``"multi"`` for cross-regulator questions.
JURISDICTIONS: Final[frozenset[str]] = frozenset({"uk-pra", "uk-fca", "eu-eba", "uk-boe", "multi"})

JURISDICTION_BY_SOURCE: Final[dict[str, str]] = {
    "pra": "uk-pra",
    "fca": "uk-fca",
    "eba": "eu-eba",
    "boe": "uk-boe",
}

QUESTION_TYPES: Final[frozenset[str]] = frozenset(
    {
        "factual",
        "definitional",
        "scope",
        "inferential",
        "navigation",
        "temporal-validity",
        "collision",
        "cross-reference",
        "negative",
    }
)

DIFFICULTIES: Final[frozenset[str]] = frozenset({"easy", "medium", "hard"})

VERIFICATION_STATUSES: Final[frozenset[str]] = frozenset(
    {
        "source-anchored",  # evidence taken from the primary source, corpus not yet indexed
        "corpus-verified",  # evidence found inside the target section of the indexed corpus
        "llm-candidate",  # produced by the expansion harness, not yet reviewed
        "human-reviewed",  # expansion candidate accepted by a human reviewer
    }
)

#: Default location of the hand-authored seed set, relative to the repo root.
#: ``benchmark.py`` lives at ``src/shiremoot_regulatory/evaluation/`` so the repo
#: root is three parents up from this file's directory.
DEFAULT_SEED_PATH: Final[Path] = (
    Path(__file__).resolve().parents[3] / "data" / "benchmark" / "r4_seed_qa_pairs.json"
)


class BenchmarkValidationError(ValueError):
    """Raised when a QA pair or target violates the benchmark schema."""


@dataclass(frozen=True)
class GroundTruthTarget:
    """One relevant location in the corpus for a QA pair."""

    source: str
    document: str
    version: str
    section: str | None
    evidence: str

    @property
    def document_key(self) -> str:
        """``source/document`` — the key used by ``forbidden_documents``."""
        return f"{self.source}/{self.document}"

    @property
    def target_id(self) -> str:
        """Canonical id; document-level targets end at the version."""
        base = f"{self.source}/{self.document}/{self.version}"
        return base if self.section is None else f"{base}/{self.section}"

    def validate(self) -> None:
        if not self.evidence.strip():
            raise BenchmarkValidationError(f"target {self.target_id!r} has empty evidence")
        if self.section is None:
            if self.source not in ALLOWED_SOURCES:
                raise BenchmarkValidationError(f"target source {self.source!r} not allowed")
            if self.document not in KNOWN_DOCUMENT_SLUGS:
                raise BenchmarkValidationError(f"target document {self.document!r} unknown")
            if not VERSION_RE.match(self.version):
                raise BenchmarkValidationError(f"target version {self.version!r} malformed")
            return
        try:
            validate_schema(
                SectionId(
                    source=self.source,
                    document=self.document,
                    version=self.version,
                    section=self.section,
                )
            )
        except ValueError as exc:
            raise BenchmarkValidationError(str(exc)) from exc


@dataclass(frozen=True)
class BenchmarkQAPair:
    """A single benchmark question with its ground truth and labels.

    ``targets`` is empty only for ``question_type == "negative"``: the
    corpus holds no answer, and the correct system behaviour is to abstain
    (the abstention-to-RAG handback in ``docs/reward_design.md``).
    ``forbidden_documents`` lists ``source/document`` keys whose retrieval
    is a known failure mode for the question (e.g. FG22/5 for an FG23/5
    collision question).
    """

    qa_id: str
    question: str
    answer: str
    tier: str
    jurisdiction: str
    question_type: str
    difficulty: str
    targets: tuple[GroundTruthTarget, ...]
    forbidden_documents: tuple[str, ...] = field(default_factory=tuple)
    verification_status: str = "source-anchored"
    source_url: str = ""
    notes: str = ""

    @property
    def is_negative(self) -> bool:
        return self.question_type == "negative"

    def validate(self) -> None:
        if not self.qa_id.strip():
            raise BenchmarkValidationError("qa_id must be non-empty")
        if not self.question.strip() or not self.answer.strip():
            raise BenchmarkValidationError(f"{self.qa_id}: question and answer must be non-empty")
        _check_member(self.qa_id, "tier", self.tier, TIERS)
        _check_member(self.qa_id, "jurisdiction", self.jurisdiction, JURISDICTIONS)
        _check_member(self.qa_id, "question_type", self.question_type, QUESTION_TYPES)
        _check_member(self.qa_id, "difficulty", self.difficulty, DIFFICULTIES)
        _check_member(
            self.qa_id, "verification_status", self.verification_status, VERIFICATION_STATUSES
        )

        if self.is_negative:
            if self.targets:
                raise BenchmarkValidationError(f"{self.qa_id}: negative pairs must have no targets")
        else:
            if not self.targets:
                raise BenchmarkValidationError(f"{self.qa_id}: non-negative pair needs a target")
            for target in self.targets:
                target.validate()
            self._check_jurisdiction_consistency()

        if self.question_type == "collision" and not self.forbidden_documents:
            raise BenchmarkValidationError(
                f"{self.qa_id}: collision pairs must name at least one forbidden document"
            )
        target_keys = {t.document_key for t in self.targets}
        overlap = target_keys.intersection(self.forbidden_documents)
        if overlap:
            raise BenchmarkValidationError(
                f"{self.qa_id}: documents {sorted(overlap)} are both target and forbidden"
            )

    def _check_jurisdiction_consistency(self) -> None:
        jurisdictions = {JURISDICTION_BY_SOURCE[t.source] for t in self.targets}
        expected = jurisdictions.pop() if len(jurisdictions) == 1 else "multi"
        if self.jurisdiction != expected:
            raise BenchmarkValidationError(
                f"{self.qa_id}: jurisdiction {self.jurisdiction!r} inconsistent with "
                f"targets (expected {expected!r})"
            )


def _check_member(qa_id: str, name: str, value: str, allowed: frozenset[str]) -> None:
    if value not in allowed:
        raise BenchmarkValidationError(f"{qa_id}: {name} {value!r} not in {sorted(allowed)}")


def validate_pairs(pairs: list[BenchmarkQAPair]) -> None:
    """Validate every pair and enforce unique ``qa_id`` values."""
    seen: set[str] = set()
    for pair in pairs:
        pair.validate()
        if pair.qa_id in seen:
            raise BenchmarkValidationError(f"duplicate qa_id {pair.qa_id!r}")
        seen.add(pair.qa_id)


def _target_from_dict(raw: dict[str, Any]) -> GroundTruthTarget:
    return GroundTruthTarget(
        source=str(raw["source"]),
        document=str(raw["document"]),
        version=str(raw["version"]),
        section=None if raw.get("section") is None else str(raw["section"]),
        evidence=str(raw["evidence"]),
    )


def pair_from_dict(raw: dict[str, Any]) -> BenchmarkQAPair:
    """Build a :class:`BenchmarkQAPair` from its JSON dict form (no validation)."""
    return BenchmarkQAPair(
        qa_id=str(raw["qa_id"]),
        question=str(raw["question"]),
        answer=str(raw["answer"]),
        tier=str(raw["tier"]),
        jurisdiction=str(raw["jurisdiction"]),
        question_type=str(raw["question_type"]),
        difficulty=str(raw["difficulty"]),
        targets=tuple(_target_from_dict(t) for t in raw.get("targets", [])),
        forbidden_documents=tuple(str(d) for d in raw.get("forbidden_documents", [])),
        verification_status=str(raw.get("verification_status", "source-anchored")),
        source_url=str(raw.get("source_url", "")),
        notes=str(raw.get("notes", "")),
    )


def pair_to_dict(pair: BenchmarkQAPair) -> dict[str, Any]:
    """JSON-serialisable dict form of a pair (tuples become lists)."""
    raw = asdict(pair)
    raw["targets"] = [asdict(t) for t in pair.targets]
    raw["forbidden_documents"] = list(pair.forbidden_documents)
    return raw


def load_pairs(path: Path | None = None) -> list[BenchmarkQAPair]:
    """Load and validate a benchmark JSON file (defaults to the R4 seed set).

    The file holds ``{"schema_version": ..., "pairs": [...]}``.
    """
    resolved = DEFAULT_SEED_PATH if path is None else path
    with resolved.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    pairs = [pair_from_dict(raw) for raw in payload["pairs"]]
    validate_pairs(pairs)
    return pairs


def dump_pairs(pairs: list[BenchmarkQAPair], path: Path, schema_version: str = "r4.1") -> None:
    """Validate then write pairs to ``path`` as deterministic, indented JSON."""
    validate_pairs(pairs)
    payload = {"schema_version": schema_version, "pairs": [pair_to_dict(p) for p in pairs]}
    with path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


#: Default split ratios (train, val, test).
DEFAULT_SPLIT_RATIOS: Final[tuple[float, float, float]] = (0.6, 0.2, 0.2)


def _split_key(qa_id: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{qa_id}".encode()).hexdigest()


def split_pairs(
    pairs: list[BenchmarkQAPair],
    ratios: tuple[float, float, float] = DEFAULT_SPLIT_RATIOS,
    salt: str = "r4",
) -> dict[str, list[BenchmarkQAPair]]:
    """Deterministic train/val/test split, stratified by tier.

    Within each tier, pairs are ordered by ``sha256(salt:qa_id)`` and cut by
    ``ratios``. The order depends only on ids and salt, so adding a pair moves
    at most the pairs of its own tier, and the R5 trainer never sees test pairs.
    """
    if len(ratios) != 3 or any(r < 0 for r in ratios) or abs(sum(ratios) - 1.0) > 1e-9:
        raise ValueError(f"ratios must be three non-negative numbers summing to 1; got {ratios}")
    splits: dict[str, list[BenchmarkQAPair]] = {"train": [], "val": [], "test": []}
    for tier in sorted(TIERS):
        bucket = sorted(
            (p for p in pairs if p.tier == tier), key=lambda p: _split_key(p.qa_id, salt)
        )
        n = len(bucket)
        n_train = round(n * ratios[0])
        n_val = round(n * ratios[1])
        splits["train"].extend(bucket[:n_train])
        splits["val"].extend(bucket[n_train : n_train + n_val])
        splits["test"].extend(bucket[n_train + n_val :])
    return splits
