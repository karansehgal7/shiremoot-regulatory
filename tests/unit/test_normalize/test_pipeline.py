"""
tests.unit.test_normalize.test_pipeline
========================================

R2.7 end-to-end corpus pipeline tests. All injection-based so the suite runs
without live network, without reportlab/pdfplumber, and without lxml:

* Harvester is a ``FakeHarvester`` that points at hand-crafted markdown
  files pre-written to a temp directory.
* Normalizer is a ``_fake_normalize`` that just reads the markdown back off
  disk (bypasses pdf_to_markdown / html_to_markdown entirely).
* Time is frozen via ``now_utc`` injection so ``generated_at`` is reproducible.

The corpus-level invariants this suite pins:

* Successful documents produce a manifest row with the full schema fields.
* Row ordering is deterministic (source, document, version).
* Section ids per row are sorted.
* Per-document failures record into ``manifest.errors`` and do NOT stop the
  pipeline — other documents still ship.
* The FG23/5 ↔ FG22/5 collision refusal from R2.6 surfaces as a ``parse``-
  stage error in the manifest, not a crashed pipeline.
* ``manifest.json`` on disk round-trips to an identical in-memory Manifest.
* Atomic write (temp file + os.replace) leaves no .tmp files behind.
* ``CORPUS_DOCUMENT_TARGETS`` covers every (source, document) pair the R4
  benchmark references, verifying the pipeline/benchmark are aligned.
"""

from __future__ import annotations

import datetime as _dt
import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from shiremoot_regulatory.evaluation import load_pairs
from shiremoot_regulatory.normalize.pipeline import (
    CORPUS_DOCUMENT_TARGETS,
    CorpusDocumentTarget,
    Manifest,
    ManifestDocumentRow,
    ManifestError,
    PipelineResult,
    default_normalize,
    run_corpus,
)

# ---------------------------------------------------------------------------
# Fake harvester + normalizer
# ---------------------------------------------------------------------------


@dataclass
class FakeHarvester:
    """Writes each target's prebuilt markdown to disk and returns the path."""

    markdown_by_target: dict[str, str]  # keyed by target_id
    missing_targets: set[str] = None  # type: ignore[assignment]

    def __post_init__(self) -> None:
        if self.missing_targets is None:
            self.missing_targets = set()

    def fetch(self, target: CorpusDocumentTarget, cache_root: Path) -> Path:
        if target.target_id in self.missing_targets:
            raise FileNotFoundError(f"fake harvester: no fixture for {target.target_id}")
        cache_root.mkdir(parents=True, exist_ok=True)
        safe_name = target.target_id.replace("/", "_")
        dest = cache_root / f"{safe_name}.md"
        dest.write_text(self.markdown_by_target[target.target_id], encoding="utf-8")
        return dest


def _fake_normalize(path: Path, expected_type: str) -> str:
    """Pretend-normalizer: markdown is already on disk, return it verbatim."""
    _ = expected_type  # ignored; the fixture is already markdown
    return path.read_text(encoding="utf-8")


FROZEN_NOW = _dt.datetime(2026, 12, 28, 21, 30, 0, tzinfo=_dt.timezone.utc)


def _frozen_now_utc() -> _dt.datetime:
    return FROZEN_NOW


# ---------------------------------------------------------------------------
# Fixture markdown bodies (small, deterministic, grammar-matching)
# ---------------------------------------------------------------------------

_SS1_23_MARKDOWN = (
    "# 1 Introduction\n\n"
    "## 1.2\n\nScope: UK-incorporated banks, building societies.\n\n"
    "# Principle 1\n\n"
    "Model identification and classification.\n\n"
    "## 1.2\n\nModel inventory requirements.\n\n"
    "## 1.3\n\nRisk-based model tiering.\n"
)

_FG23_5_MARKDOWN = (
    "# Part A: Introduction and interpretation\n\n"
    "## 1.9\n\nProportionality level definition under SYSC 19D.\n\n"
    "# Part B: Proportionality levels\n\n"
    "## 2.2\n\nDual-regulated firms with total assets exceeding £50bn.\n\n"
    "# Part D: Guidance to firms in levels\n\n"
    "## 4.1\n\nLevel one guidance.\n"
)

_PRIN_MARKDOWN = (
    "# 2 The Principles\n\n"
    "## 2.1\n\nPrinciple 1 (Integrity). Cross-reference pra/ss1-23/v2023-05/P1.1.\n\n"
    "# 2A The Consumer Duty\n\n"
    "## 2A.1.17G\n\nGuidance pointing to FG22/5.\n"
)

_MPR_MARKDOWN = (
    "# Monetary Policy Summary\n\n"
    "MPC voted 7-2 to maintain Bank Rate at 5.25%.\n\n"
    "# 1 The economic outlook\n\n"
    "## 1.1\n\nConditioning assumptions.\n"
)


# ---------------------------------------------------------------------------
# Happy path
# ---------------------------------------------------------------------------


def _four_target_harness() -> FakeHarvester:
    """Four-document fixture covering PRA + FCA + BoE with a PRIN cross-ref."""
    markdown = {
        "pra/ss1-23/v2023-05": _SS1_23_MARKDOWN,
        "fca/fg23-5/v2023-12": _FG23_5_MARKDOWN,
        "fca/prin/v2026-12": _PRIN_MARKDOWN,
        "boe/monetary-policy-report/v2024-05": _MPR_MARKDOWN,
    }
    return FakeHarvester(markdown_by_target=markdown)


def _four_targets() -> list[CorpusDocumentTarget]:
    return [
        CorpusDocumentTarget("pra", "ss1-23", "v2023-05", "https://x/ss1-23", "pdf"),
        CorpusDocumentTarget("fca", "fg23-5", "v2023-12", "https://x/fg23-5", "pdf"),
        CorpusDocumentTarget("fca", "prin", "v2026-12", "https://x/prin", "pdf"),
        CorpusDocumentTarget("boe", "monetary-policy-report", "v2024-05", "https://x/mpr", "pdf"),
    ]


def test_happy_path_four_documents(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )

    assert isinstance(result, PipelineResult)
    assert result.manifest.corpus_version == "2026-12"
    assert result.manifest.generated_at == FROZEN_NOW.isoformat()
    assert len(result.manifest.documents) == 4
    assert result.manifest.errors == []
    assert result.manifest_path == tmp_path / "manifest.json"
    assert result.manifest_path.exists()


def test_rows_are_sorted_by_source_document_version(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    keys = [(r.source, r.document, r.version) for r in result.manifest.documents]
    assert keys == sorted(keys)


def test_section_ids_are_sorted_per_row(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    for row in result.manifest.documents:
        assert row.section_ids == sorted(row.section_ids)


def test_mpr_row_has_mps_and_chapter_sections(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    mpr = next(r for r in result.manifest.documents if r.document == "monetary-policy-report")
    assert "MPS" in mpr.section_ids
    assert "1" in mpr.section_ids
    assert "1.1" in mpr.section_ids
    assert mpr.doctype == "unknown"  # mpr slug has no DOCTYPE_PREFIX_MAP entry (expected)
    assert mpr.jurisdiction == "uk-boe"
    assert mpr.published_date == "2024-05-01"


def test_ss1_23_row_has_p_prefix_principles(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    ss = next(r for r in result.manifest.documents if r.document == "ss1-23")
    assert "1.2" in ss.section_ids  # Introduction scope paragraph
    assert "P1" in ss.section_ids
    assert "P1.2" in ss.section_ids  # Principle 1.2 (model inventory)
    assert "P1.3" in ss.section_ids
    assert ss.doctype == "supervisory-statement"
    assert ss.jurisdiction == "uk-pra"
    assert ss.published_date == "2023-05-01"


def test_prin_row_strips_rule_type_suffix(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    prin = next(r for r in result.manifest.documents if r.document == "prin")
    assert "2A.1.17" in prin.section_ids
    assert "2A.1.17G" not in prin.section_ids
    assert prin.doctype == "sourcebook"


def test_internal_references_flow_from_metadata_enrich(tmp_path: Path) -> None:
    """PRIN body cross-references ``pra/ss1-23/v2023-05/P1.1`` — enrich picks it up."""
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    prin = next(r for r in result.manifest.documents if r.document == "prin")
    assert "pra/ss1-23/v2023-05/P1.1" in prin.internal_references


# ---------------------------------------------------------------------------
# Per-document error handling (pipeline keeps going)
# ---------------------------------------------------------------------------


def test_harvester_error_recorded_but_pipeline_continues(tmp_path: Path) -> None:
    harness = _four_target_harness()
    harness.missing_targets = {"pra/ss1-23/v2023-05"}
    result = run_corpus(
        _four_targets(),
        harvester=harness,
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    assert len(result.manifest.documents) == 3
    assert len(result.manifest.errors) == 1
    err = result.manifest.errors[0]
    assert err.target == "pra/ss1-23/v2023-05"
    assert err.stage == "fetch"


def test_parse_collision_surfaces_as_parse_stage_error(tmp_path: Path) -> None:
    """Consumer-Duty markdown claimed as FG23/5 records a parse error, not a crash."""
    bad = {
        "fca/fg23-5/v2023-12": (
            "# Part A\n\n"
            "## 1\n\nThis finalised guidance explains the Consumer Duty "
            "(Principle 12) and PRIN 2A.\n"
        ),
        "fca/prin/v2026-12": _PRIN_MARKDOWN,
    }
    harness = FakeHarvester(markdown_by_target=bad)
    targets = [
        CorpusDocumentTarget("fca", "fg23-5", "v2023-12", "https://x/fg23-5", "pdf"),
        CorpusDocumentTarget("fca", "prin", "v2026-12", "https://x/prin", "pdf"),
    ]
    result = run_corpus(
        targets,
        harvester=harness,
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    assert len(result.manifest.documents) == 1
    assert result.manifest.documents[0].document == "prin"
    assert len(result.manifest.errors) == 1
    assert result.manifest.errors[0].stage == "parse"
    assert result.manifest.errors[0].target == "fca/fg23-5/v2023-12"


def test_normalize_error_recorded(tmp_path: Path) -> None:
    def failing_normalize(_path: Path, _expected_type: str) -> str:
        raise RuntimeError("synthetic normalize failure")

    result = run_corpus(
        [CorpusDocumentTarget("pra", "ss1-23", "v2023-05", "https://x", "pdf")],
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=failing_normalize,
        now_utc=_frozen_now_utc,
    )
    assert result.manifest.documents == []
    assert len(result.manifest.errors) == 1
    assert result.manifest.errors[0].stage == "normalize"


# ---------------------------------------------------------------------------
# Manifest JSON write + round-trip
# ---------------------------------------------------------------------------


def test_manifest_json_round_trip(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    with result.manifest_path.open(encoding="utf-8") as handle:
        payload = json.load(handle)
    assert payload["corpus_version"] == "2026-12"
    assert payload["generated_at"] == FROZEN_NOW.isoformat()
    assert len(payload["documents"]) == 4
    # Field presence check on every document row (schema contract).
    for row in payload["documents"]:
        for field_name in (
            "source",
            "document",
            "version",
            "url",
            "expected_type",
            "sha256",
            "section_count",
            "section_ids",
            "doctype",
            "jurisdiction",
            "published_date",
            "internal_references",
        ):
            assert field_name in row, f"missing field {field_name!r} in manifest row"


def test_manifest_write_is_atomic_leaves_no_tmp_files(tmp_path: Path) -> None:
    run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    tmp_leftover = list(tmp_path.glob("*.tmp"))
    assert tmp_leftover == []


def test_write_manifest_false_skips_disk_write(tmp_path: Path) -> None:
    result = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path,
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
        write_manifest=False,
    )
    assert result.manifest_path is None
    assert not (tmp_path / "manifest.json").exists()
    # In-memory manifest still fully populated.
    assert len(result.manifest.documents) == 4


def test_pipeline_is_deterministic(tmp_path: Path) -> None:
    first = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path / "a",
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    second = run_corpus(
        _four_targets(),
        harvester=_four_target_harness(),
        output_dir=tmp_path / "b",
        normalize_fn=_fake_normalize,
        now_utc=_frozen_now_utc,
    )
    # Both manifests serialise to the same JSON bytes.
    assert first.manifest_path.read_bytes() == second.manifest_path.read_bytes()


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------


def test_run_corpus_rejects_empty_target_set(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="at least one target"):
        run_corpus(
            [],
            harvester=_four_target_harness(),
            output_dir=tmp_path,
            normalize_fn=_fake_normalize,
            now_utc=_frozen_now_utc,
        )


def test_corpus_target_rejects_unknown_source() -> None:
    with pytest.raises(ValueError, match="unknown source"):
        CorpusDocumentTarget("sec", "ss1-23", "v2023-05", "https://x", "pdf")


def test_corpus_target_rejects_unknown_expected_type() -> None:
    with pytest.raises(ValueError, match="unknown expected_type"):
        CorpusDocumentTarget("pra", "ss1-23", "v2023-05", "https://x", "docx")


def test_default_normalize_rejects_unsupported_type(tmp_path: Path) -> None:
    (tmp_path / "f.bin").write_bytes(b"\x00")
    with pytest.raises(ValueError, match="unsupported expected_type"):
        default_normalize(tmp_path / "f.bin", "docx")


# ---------------------------------------------------------------------------
# CORPUS_DOCUMENT_TARGETS invariants + benchmark alignment
# ---------------------------------------------------------------------------


def test_corpus_targets_shape() -> None:
    """Nine pipeline-processable documents with no index pages mixed in."""
    assert len(CORPUS_DOCUMENT_TARGETS) == 9
    sources = {t.source for t in CORPUS_DOCUMENT_TARGETS}
    assert sources == {"pra", "fca", "eba", "boe"}
    # All nine are PDFs in the current R1 target set (index pages excluded).
    assert all(t.expected_type == "pdf" for t in CORPUS_DOCUMENT_TARGETS)


def test_corpus_targets_cover_every_r4_benchmark_document_pair() -> None:
    """Every (source, document, version) the R4 benchmark references is in-corpus."""
    pairs = load_pairs()
    benchmark_tuples = {(t.source, t.document, t.version) for pair in pairs for t in pair.targets}
    corpus_tuples = {(t.source, t.document, t.version) for t in CORPUS_DOCUMENT_TARGETS}
    # Every benchmark tuple must be served by the corpus.
    uncovered = benchmark_tuples - corpus_tuples
    assert uncovered == set(), f"R4 benchmark references documents not in corpus: {uncovered}"


# ---------------------------------------------------------------------------
# Manifest dataclass sanity
# ---------------------------------------------------------------------------


def test_manifest_dataclasses_are_frozen() -> None:
    from dataclasses import FrozenInstanceError

    row = ManifestDocumentRow(
        source="pra",
        document="ss1-23",
        version="v2023-05",
        url="https://x",
        expected_type="pdf",
        sha256="0" * 64,
        section_count=0,
        section_ids=[],
        doctype="supervisory-statement",
        jurisdiction="uk-pra",
        published_date="2023-05-01",
        internal_references=[],
    )
    with pytest.raises(FrozenInstanceError):
        row.source = "fca"  # type: ignore[misc]

    err = ManifestError(target="pra/ss1-23/v2023-05", stage="fetch", message="boom")
    assert err.stage == "fetch"

    manifest = Manifest(
        corpus_version="2026-12",
        generated_at=FROZEN_NOW.isoformat(),
        documents=[row],
    )
    assert manifest.documents[0] is row
    assert manifest.dedup_clusters == []
    assert manifest.errors == []
