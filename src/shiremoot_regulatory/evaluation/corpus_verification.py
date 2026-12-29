"""
corpus_verification.py
======================

Flip R4 benchmark pairs from ``verification_status = "source-anchored"``
(hand-authored from the primary source PDF text) to ``"corpus-verified"``
(evidence phrase actually found inside the target section of the live
R2.7-produced corpus) after R2.7's :func:`run_corpus` has materialised
the sectioned documents.

The verification algorithm is NFKC Unicode normalisation + ligature +
dash expansion + whitespace collapse + case-fold + substring match.
This tolerates the drift that PDF→Markdown normalisation introduces
(ligatures ``ﬁ`` → ``fi``, en/em dashes vs ASCII hyphen, non-breaking
spaces, line-wrap-induced whitespace), while refusing matches that
differ in any meaningful token.

Section lookup follows the retrieval semantics in
``docs/r4_benchmark_design.md``:

* target.section ``"P1.2"`` matches the ``"P1.2"`` key exactly, then
  (if that is absent) any descendant ``"P1.2.*"``.
* target.section ``None`` (document-level) matches every section of the
  document — any one hit is enough.

Verification outcomes are reported per pair and can be applied back to
``r4_seed_qa_pairs.json`` via :func:`apply_verifications`. Pairs that
pass become ``"corpus-verified"``; pairs that fail are left at their
current status and reported for hand-review. Negative pairs
(question_type == ``"negative"``) are skipped — their correct corpus
state is "no answer here", not a passing substring match.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Final

from shiremoot_regulatory.evaluation.benchmark import (
    BenchmarkQAPair,
    GroundTruthTarget,
    dump_pairs,
    load_pairs,
)
from shiremoot_regulatory.normalize.section_ids import SectionedDocument

# Dash code points to normalise to ASCII hyphen. Covered: en-dash (U+2013),
# em-dash (U+2014), hyphen (U+2010), non-breaking hyphen (U+2011),
# minus sign (U+2212), figure dash (U+2012), horizontal bar (U+2015).
_DASH_CHARS: Final[str] = "\u2013\u2014\u2010\u2011\u2212\u2012\u2015"

# Whitespace collapse pattern — any run of whitespace becomes one space.
_WS_RE: Final[re.Pattern[str]] = re.compile(r"\s+")


class VerificationOutcome(str, Enum):
    """Per-target outcome of the evidence-in-section check."""

    MATCH = "match"
    NO_MATCH = "no_match"
    SECTION_MISSING = "section_missing"
    DOCUMENT_MISSING = "document_missing"


@dataclass(frozen=True)
class TargetVerification:
    """One target's verification result within a pair."""

    target: GroundTruthTarget
    outcome: VerificationOutcome
    matched_section_path: str | None  # section where the evidence was found, if any


@dataclass(frozen=True)
class PairVerification:
    """A pair's aggregate verification result across all its targets."""

    qa_id: str
    target_results: tuple[TargetVerification, ...]
    is_negative: bool

    @property
    def is_fully_verified(self) -> bool:
        """True iff every target matched (and the pair has targets)."""
        if self.is_negative or not self.target_results:
            return False
        return all(t.outcome == VerificationOutcome.MATCH for t in self.target_results)


@dataclass(frozen=True)
class VerificationReport:
    """Aggregate report over an entire benchmark run."""

    pair_results: tuple[PairVerification, ...]

    @property
    def verified_count(self) -> int:
        return sum(1 for p in self.pair_results if p.is_fully_verified)

    @property
    def failed_count(self) -> int:
        return sum(
            1
            for p in self.pair_results
            if not p.is_fully_verified and not p.is_negative and p.target_results
        )

    @property
    def negative_count(self) -> int:
        return sum(1 for p in self.pair_results if p.is_negative)

    def fail_detail_lines(self) -> list[str]:
        """Human-readable lines describing each failed pair for hand-review."""
        lines: list[str] = []
        for pair in self.pair_results:
            if pair.is_fully_verified or pair.is_negative or not pair.target_results:
                continue
            for target_result in pair.target_results:
                if target_result.outcome == VerificationOutcome.MATCH:
                    continue
                target = target_result.target
                lines.append(f"  {pair.qa_id}: {target.target_id} -> {target_result.outcome.value}")
        return lines


# ---------------------------------------------------------------------------
# Normalisation + matching
# ---------------------------------------------------------------------------


def normalize_for_match(text: str) -> str:
    """NFKC + ligature + dash expansion + whitespace collapse + case-fold.

    The output is idempotent: ``normalize_for_match(normalize_for_match(x))``
    equals ``normalize_for_match(x)`` for any ``x``.
    """
    # NFKC decomposes compatibility characters: ligatures like U+FB01 (fi)
    # become their ASCII equivalents, full-width Latin collapses, etc.
    normalised = unicodedata.normalize("NFKC", text)
    # Dash family -> ASCII hyphen.
    dash_table = str.maketrans(dict.fromkeys(_DASH_CHARS, "-"))
    normalised = normalised.translate(dash_table)
    # Non-breaking + narrow no-break spaces -> ordinary space.
    normalised = normalised.replace("\u00a0", " ").replace("\u202f", " ")
    # Collapse any whitespace run (including newlines, tabs) to one space.
    normalised = _WS_RE.sub(" ", normalised)
    return normalised.strip().casefold()


def evidence_matches_section(evidence: str, section_text: str) -> bool:
    """True iff the normalised evidence is a substring of the normalised section."""
    if not evidence.strip():
        return False
    return normalize_for_match(evidence) in normalize_for_match(section_text)


# ---------------------------------------------------------------------------
# Section lookup (exact + descendant)
# ---------------------------------------------------------------------------


def candidate_section_paths(
    target_section: str | None, all_section_paths: Iterable[str]
) -> list[str]:
    """Return the section paths in ``all_section_paths`` that match ``target_section``.

    * ``target_section = None`` -> every path (document-level match).
    * Exact path hit -> just that path.
    * Otherwise -> every descendant (``startswith(target_section + ".")``).
    """
    paths = list(all_section_paths)
    if target_section is None:
        return paths
    exact = [p for p in paths if p == target_section]
    if exact:
        return exact
    prefix = target_section + "."
    return [p for p in paths if p.startswith(prefix)]


# ---------------------------------------------------------------------------
# Per-target / per-pair verification
# ---------------------------------------------------------------------------


def verify_target(
    target: GroundTruthTarget,
    sectioned_documents: Mapping[str, SectionedDocument],
) -> TargetVerification:
    """Verify one target against the harvested corpus's sectioned documents."""
    doc_key = f"{target.source}/{target.document}/{target.version}"
    doc = sectioned_documents.get(doc_key)
    if doc is None:
        return TargetVerification(
            target=target, outcome=VerificationOutcome.DOCUMENT_MISSING, matched_section_path=None
        )
    candidates = candidate_section_paths(target.section, doc.sections.keys())
    if not candidates:
        return TargetVerification(
            target=target, outcome=VerificationOutcome.SECTION_MISSING, matched_section_path=None
        )
    for section_path in candidates:
        if evidence_matches_section(target.evidence, doc.sections[section_path]):
            return TargetVerification(
                target=target,
                outcome=VerificationOutcome.MATCH,
                matched_section_path=section_path,
            )
    return TargetVerification(
        target=target, outcome=VerificationOutcome.NO_MATCH, matched_section_path=None
    )


def verify_pair(
    pair: BenchmarkQAPair,
    sectioned_documents: Mapping[str, SectionedDocument],
) -> PairVerification:
    """Verify every target of one pair against the sectioned corpus."""
    target_results = tuple(verify_target(t, sectioned_documents) for t in pair.targets)
    return PairVerification(
        qa_id=pair.qa_id, target_results=target_results, is_negative=pair.is_negative
    )


def verify_pairs(
    pairs: Iterable[BenchmarkQAPair],
    sectioned_documents: Mapping[str, SectionedDocument],
) -> VerificationReport:
    """Verify every pair against the sectioned corpus and return the full report."""
    return VerificationReport(
        pair_results=tuple(verify_pair(p, sectioned_documents) for p in pairs)
    )


# ---------------------------------------------------------------------------
# Applying verification outcomes back to the benchmark file
# ---------------------------------------------------------------------------


def apply_verifications(
    pairs: list[BenchmarkQAPair], report: VerificationReport
) -> list[BenchmarkQAPair]:
    """Return a new pair list with ``verification_status`` flipped for passes.

    Only pairs currently at ``"source-anchored"`` are promoted — pairs already
    at ``"human-reviewed"`` or ``"corpus-verified"`` are left alone (we never
    demote). Failed and negative pairs keep their current status.
    """
    by_id = {p.qa_id: p for p in report.pair_results}
    updated: list[BenchmarkQAPair] = []
    for pair in pairs:
        result = by_id.get(pair.qa_id)
        if (
            result is not None
            and result.is_fully_verified
            and pair.verification_status == "source-anchored"
        ):
            updated.append(_replace_status(pair, "corpus-verified"))
        else:
            updated.append(pair)
    return updated


def _replace_status(pair: BenchmarkQAPair, new_status: str) -> BenchmarkQAPair:
    """Return a copy of ``pair`` with ``verification_status`` replaced.

    ``BenchmarkQAPair`` is frozen, so we rebuild it via its constructor rather
    than mutating in place.
    """
    return BenchmarkQAPair(
        qa_id=pair.qa_id,
        question=pair.question,
        answer=pair.answer,
        tier=pair.tier,
        jurisdiction=pair.jurisdiction,
        question_type=pair.question_type,
        difficulty=pair.difficulty,
        targets=pair.targets,
        forbidden_documents=pair.forbidden_documents,
        verification_status=new_status,
        source_url=pair.source_url,
        notes=pair.notes,
    )


# ---------------------------------------------------------------------------
# End-to-end disk entry point (used by the CLI shim)
# ---------------------------------------------------------------------------


def verify_benchmark_against_corpus(
    *,
    benchmark_path: Path,
    sectioned_documents: Mapping[str, SectionedDocument],
    write_path: Path | None = None,
) -> VerificationReport:
    """Load the benchmark, verify every pair, optionally rewrite the JSON.

    Returns the full :class:`VerificationReport` regardless of whether the
    benchmark file was rewritten. Pass ``write_path`` to persist the updated
    pairs; omit it for a dry run that only inspects outcomes.
    """
    pairs = load_pairs(benchmark_path)
    report = verify_pairs(pairs, sectioned_documents)
    if write_path is not None:
        updated = apply_verifications(pairs, report)
        dump_pairs(updated, write_path)
    return report


def format_summary(report: VerificationReport) -> str:
    """Human-readable one-block summary of the verification report."""
    total = len(report.pair_results)
    lines = [
        "Corpus verification summary",
        f"  Total pairs:          {total}",
        f"  Verified (newly or already): {report.verified_count}",
        f"  Failed (need review):        {report.failed_count}",
        f"  Negative (skipped):          {report.negative_count}",
    ]
    fails = report.fail_detail_lines()
    if fails:
        lines.append("Failed targets:")
        lines.extend(fails)
    return "\n".join(lines)
