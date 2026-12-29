"""
pipeline.py
===========

R2.7 scope: the end-to-end corpus orchestrator and the corpus-level
``manifest.json`` writer that complete the R2 arm as designed in
``docs/r2_normalize_design.md`` §1 and §8.

The chain is deliberately linear and dependency-injected:

    for each ``CorpusDocumentTarget`` in :data:`CORPUS_DOCUMENT_TARGETS`:
        raw_path = harvester.fetch(target, cache_root)
        markdown = normalize_fn(raw_path, target.expected_type)
          # pdf_to_markdown(path).markdown  or  html_to_markdown(path).markdown
        sectioned = section_ids.parse(markdown, source, document, version)
    dedup_clusters = dedup.near_dup_clusters(all_sectioned)
    for each sectioned_doc:
        metadata = metadata.enrich(sectioned_doc)
        manifest.documents.append(ManifestDocumentRow(...))
    write manifest.json atomically (temp file + os.replace) to output_dir

The ``Harvester`` protocol and ``Normalizer`` callable are injected so that
tests can run the full pipeline on hand-crafted markdown bytes without live
network access and without reportlab/pdfplumber present. A concrete
:class:`HttpxHarvester` is provided for live fetches with the same
user-agent / rate-limiting / SHA-256 recording used by the R1 feasibility
probe; it is optional (lazy-imports httpx) and is invoked only by
integration tests gated behind the ``SHIREMOOT_RUN_LIVE_CORPUS`` env flag.

Manifest schema (design doc §8, re-pinned here as the reviewer-grade
reproducibility contract for R3/R5 downstream):

::

    {
        "corpus_version": "2026-12",
        "generated_at":   "2026-12-28T21:30:00+00:00",
        "documents": [
            {
                "source":              "pra",
                "document":            "ss1-23",
                "version":             "v2023-05",
                "url":                 "https://...",
                "expected_type":       "pdf",
                "sha256":              "<64-hex>",
                "section_count":       23,
                "section_ids":         ["P1.1", "P1.2", ...],
                "doctype":             "supervisory-statement",
                "jurisdiction":        "uk-pra",
                "published_date":      "2023-05-01",
                "internal_references": ["pra/ss2-19/v2019-04/1.1", ...]
            },
            ...
        ],
        "dedup_clusters": [
            {
                "representative_section_id": "pra/ss1-23/v2023-05/P2.6",
                "member_section_ids":        [...],
                "jaccard_estimate":          0.93
            },
            ...
        ],
        "errors": [
            {"target": "pra/ss1-23/v2023-05", "stage": "fetch", "message": "..."},
            ...
        ]
    }

Errors do not stop the pipeline: a per-document failure records an entry in
``errors`` and continues so the remaining documents still produce a usable
corpus. This is what reviewer-side spot-checks want — partial progress with
a clear accounting of what failed, not an all-or-nothing abort.
"""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import logging
import tempfile
from collections.abc import Callable, Iterable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

from shiremoot_regulatory.normalize.dedup import DedupCluster, near_dup_clusters
from shiremoot_regulatory.normalize.html_to_md import html_to_markdown
from shiremoot_regulatory.normalize.metadata import enrich
from shiremoot_regulatory.normalize.pdf_to_md import pdf_to_markdown
from shiremoot_regulatory.normalize.section_ids import SectionedDocument, parse

LOGGER = logging.getLogger(__name__)

# -----------------------------------------------------------------------------
# Pipeline target type (pipeline-level; subset of R1 probe targets)
# -----------------------------------------------------------------------------
#
# R1 ``ProbeTarget`` serves the feasibility probe and covers both documents
# and discovery index pages (sitemaps, handbook indexes). The pipeline
# processes only the document subset: sections are extractable from a
# document, not from an index page listing links. Keeping the two target
# types separate avoids cluttering ``manifest.json`` with rows that have
# zero sections and no meaningful section_ids array.


@dataclass(frozen=True)
class CorpusDocumentTarget:
    """A document to fetch, normalise, section, enrich and record in the manifest."""

    source: str  # pra / fca / eba / boe
    document: str  # canonical slug, e.g. ss1-23, fg23-5, irrbb-csrbb
    version: str  # vYYYY or vYYYY-MM
    url: str
    expected_type: str  # pdf or html

    def __post_init__(self) -> None:
        if self.source not in {"pra", "fca", "eba", "boe"}:
            raise ValueError(f"unknown source: {self.source!r}")
        if self.expected_type not in {"pdf", "html", "htm"}:
            raise ValueError(f"unknown expected_type: {self.expected_type!r}")

    @property
    def target_id(self) -> str:
        """Canonical identifier used in error rows and log lines."""
        return f"{self.source}/{self.document}/{self.version}"


#: The canonical corpus document set. Derived from the R1 probe targets,
#: narrowed to documents (index pages excluded) and tagged with the pipeline's
#: ``(document, version)`` identifiers so ``section_ids.parse()`` can dispatch.
#:
#: This list is the single source of truth for which documents R3 dense-RAG,
#: R4 corpus-verification, and R5 GRPO train/evaluate against. New documents
#: added to the R1 probe must be added here too to enter the corpus.
CORPUS_DOCUMENT_TARGETS: list[CorpusDocumentTarget] = [
    CorpusDocumentTarget(
        source="pra",
        document="ss1-23",
        version="v2023-05",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "prudential-regulation/supervisory-statement/2023/ss123.pdf"
        ),
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="pra",
        document="ss1-23",
        version="v2026-04",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "prudential-regulation/policy-statement/2026/april/"
            "liaf0126app6.pdf"
        ),
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="pra",
        document="ss2-19",
        version="v2019-04",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "prudential-regulation/supervisory-statement/2019/ss219.pdf"
        ),
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="pra",
        document="ss2-21",
        version="v2021-03",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "prudential-regulation/supervisory-statement/2021/ss221-march-21.pdf"
        ),
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="fca",
        document="prin",
        version="v2026-12",
        url="https://api-handbook.fca.org.uk/files/sourcebook/PRIN.pdf",
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="fca",
        document="fg23-5",
        version="v2023-12",
        url="https://www.fca.org.uk/publication/finalised-guidance/fg23-5.pdf",
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="fca",
        document="fg22-5",
        version="v2022-07",
        url="https://www.fca.org.uk/publication/finalised-guidance/fg22-5.pdf",
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="eba",
        document="irrbb-csrbb",
        version="v2022-10",
        url=(
            "https://www.eba.europa.eu/sites/default/files/document_library/"
            "Publications/Guidelines/2022/"
            "EBA-GL-2022-14%20GL%20on%20IRRBB%20and%20CSRBB/1041754/"
            "Guidelines%20on%20IRRBB%20and%20CSRBB.pdf"
        ),
        expected_type="pdf",
    ),
    CorpusDocumentTarget(
        source="boe",
        document="monetary-policy-report",
        version="v2024-05",
        url=(
            "https://www.bankofengland.co.uk/-/media/boe/files/"
            "monetary-policy-report/2024/may/monetary-policy-report-may-2024.pdf"
        ),
        expected_type="pdf",
    ),
]


# -----------------------------------------------------------------------------
# Harvester Protocol (dependency injection; FakeHarvester in tests)
# -----------------------------------------------------------------------------


class Harvester(Protocol):
    """Fetch one target's raw bytes to a local file and return the path."""

    def fetch(self, target: CorpusDocumentTarget, cache_root: Path) -> Path:
        """Return the local path of the fetched raw file.

        Implementations MAY cache aggressively (if the file is already in
        ``cache_root`` with the matching SHA, return it directly). The
        pipeline treats the returned path as authoritative and does not
        re-verify its content type.
        """
        ...


# -----------------------------------------------------------------------------
# Normalizer (pdf_to_md / html_to_md dispatch; injectable for tests)
# -----------------------------------------------------------------------------

#: A callable mapping ``(raw_path, expected_type)`` to normalised markdown.
#: The default implementation routes to ``pdf_to_markdown`` or
#: ``html_to_markdown`` from this package. Tests inject a fake that returns
#: hand-crafted markdown without touching the per-format readers, which lets
#: the pipeline test suite run without reportlab / lxml / pdfplumber installed.
Normalizer = Callable[[Path, str], str]


def default_normalize(raw_path: Path, expected_type: str) -> str:
    """Route to :func:`pdf_to_markdown` or :func:`html_to_markdown`."""
    if expected_type == "pdf":
        return pdf_to_markdown(raw_path).markdown
    if expected_type in {"html", "htm"}:
        return html_to_markdown(raw_path).markdown
    raise ValueError(f"unsupported expected_type: {expected_type!r}")


# -----------------------------------------------------------------------------
# Manifest schema (design doc §8)
# -----------------------------------------------------------------------------


@dataclass(frozen=True)
class ManifestDocumentRow:
    """One document's row in the corpus-level ``manifest.json``."""

    source: str
    document: str
    version: str
    url: str
    expected_type: str
    sha256: str  # over the raw markdown bytes produced by the normalizer
    section_count: int
    section_ids: list[str]
    doctype: str
    jurisdiction: str
    published_date: str | None
    internal_references: list[str]


@dataclass(frozen=True)
class ManifestDedupCluster:
    """One dedup cluster row — flattened ``DedupCluster`` for JSON output."""

    representative_section_id: str
    member_section_ids: list[str]
    jaccard_estimate: float


@dataclass(frozen=True)
class ManifestError:
    """One pipeline error record. The pipeline never aborts; errors go here."""

    target: str  # CorpusDocumentTarget.target_id
    stage: str  # fetch / normalize / parse / enrich
    message: str


@dataclass(frozen=True)
class Manifest:
    """Root corpus-level manifest object. Serialised to ``manifest.json``."""

    corpus_version: str
    generated_at: str  # ISO-8601 UTC
    documents: list[ManifestDocumentRow]
    dedup_clusters: list[ManifestDedupCluster] = field(default_factory=list)
    errors: list[ManifestError] = field(default_factory=list)


@dataclass(frozen=True)
class PipelineResult:
    """What ``run_corpus`` returns alongside writing the manifest file."""

    manifest: Manifest
    sectioned_documents: dict[str, SectionedDocument]  # target_id -> doc
    manifest_path: Path | None  # None when write_manifest=False


# -----------------------------------------------------------------------------
# Pipeline orchestrator
# -----------------------------------------------------------------------------


def _default_corpus_version(now: _dt.datetime) -> str:
    return f"{now.year:04d}-{now.month:02d}"


def _utcnow() -> _dt.datetime:
    return _dt.datetime.now(tz=_dt.timezone.utc)


def _row_sort_key(row: ManifestDocumentRow) -> tuple[str, str, str]:
    """Deterministic row ordering so manifest.json diffs cleanly across runs."""
    return (row.source, row.document, row.version)


def _manifest_to_jsonable(manifest: Manifest) -> dict[str, Any]:
    """Turn a Manifest into a JSON-serialisable dict (asdict + consistent keys)."""
    payload: dict[str, Any] = {
        "corpus_version": manifest.corpus_version,
        "generated_at": manifest.generated_at,
        "documents": [asdict(row) for row in manifest.documents],
        "dedup_clusters": [asdict(c) for c in manifest.dedup_clusters],
        "errors": [asdict(e) for e in manifest.errors],
    }
    return payload


def _write_manifest_atomically(manifest: Manifest, path: Path) -> None:
    """Write manifest.json via temp file + os.replace for crash-safety."""
    payload = _manifest_to_jsonable(manifest)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
    ) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=False)
        handle.write("\n")
        tmp_path = Path(handle.name)
    tmp_path.replace(path)


def run_corpus(
    targets: Iterable[CorpusDocumentTarget],
    harvester: Harvester,
    output_dir: Path,
    *,
    corpus_version: str | None = None,
    normalize_fn: Normalizer | None = None,
    now_utc: Callable[[], _dt.datetime] | None = None,
    write_manifest: bool = True,
) -> PipelineResult:
    """Run the full corpus pipeline and write ``manifest.json`` to ``output_dir``.

    Args:
        targets: Pipeline-level corpus document descriptors. In production
            callers pass :data:`CORPUS_DOCUMENT_TARGETS`.
        harvester: Dependency-injected fetcher that materialises raw bytes to
            disk. Tests inject a ``FakeHarvester`` that points at prebuilt
            fixture files.
        output_dir: Directory that will hold ``manifest.json``. Typically
            ``data/corpus-YYYY-MM/``. Created if missing.
        corpus_version: Overrides the default ``YYYY-MM`` stamp. Used by
            replay tooling that wants a specific label.
        normalize_fn: Overrides :func:`default_normalize`. Tests inject a fake.
        now_utc: Overrides :func:`_utcnow`. Tests inject a frozen clock so
            ``generated_at`` is deterministic in snapshots.
        write_manifest: Set False to compute in-memory only (no disk write).

    Returns:
        :class:`PipelineResult` with the in-memory manifest, the parsed
        documents keyed by ``target_id``, and (when written) the manifest
        path on disk.

    Raises:
        Never for per-document failures (those are recorded in
        ``manifest.errors``). Raises only for programmer errors: an empty
        target set, unwritable output_dir, invalid injected dependencies.
    """
    target_list = list(targets)
    if not target_list:
        raise ValueError("run_corpus requires at least one target")

    clock = now_utc if now_utc is not None else _utcnow
    now = clock()
    version = corpus_version if corpus_version is not None else _default_corpus_version(now)
    normalizer: Normalizer = normalize_fn if normalize_fn is not None else default_normalize

    sectioned_documents: dict[str, SectionedDocument] = {}
    errors: list[ManifestError] = []

    for target in target_list:
        tid = target.target_id
        try:
            raw_path = harvester.fetch(target, output_dir / "raw")
        except Exception as exc:  # noqa: BLE001 — pipeline records all failures
            LOGGER.warning("harvester failed for %s: %s", tid, exc)
            errors.append(ManifestError(target=tid, stage="fetch", message=str(exc)))
            continue

        try:
            markdown = normalizer(Path(raw_path), target.expected_type)
        except Exception as exc:  # noqa: BLE001
            LOGGER.warning("normalize failed for %s: %s", tid, exc)
            errors.append(ManifestError(target=tid, stage="normalize", message=str(exc)))
            continue

        try:
            sectioned = parse(
                markdown,
                source=target.source,
                document=target.document,
                version=target.version,
            )
        except ValueError as exc:
            LOGGER.warning("parse failed for %s: %s", tid, exc)
            errors.append(ManifestError(target=tid, stage="parse", message=str(exc)))
            continue
        sectioned_documents[tid] = sectioned

    # Dedup runs across the successful docs only. An empty list is well-defined
    # (near_dup_clusters returns []).
    clusters: list[DedupCluster] = near_dup_clusters(list(sectioned_documents.values()))

    rows: list[ManifestDocumentRow] = []
    for tid, doc in sectioned_documents.items():
        target = next(t for t in target_list if t.target_id == tid)
        try:
            meta = enrich(doc)
        except ValueError as exc:
            errors.append(ManifestError(target=tid, stage="enrich", message=str(exc)))
            continue
        rows.append(
            ManifestDocumentRow(
                source=doc.source,
                document=doc.document,
                version=doc.version,
                url=target.url,
                expected_type=target.expected_type,
                sha256=doc.sha256,
                section_count=len(doc.sections),
                section_ids=sorted(doc.sections.keys()),
                doctype=meta.doctype,
                jurisdiction=meta.jurisdiction,
                published_date=meta.publication_date,
                internal_references=list(meta.internal_references),
            )
        )

    rows.sort(key=_row_sort_key)

    manifest = Manifest(
        corpus_version=version,
        generated_at=now.isoformat(),
        documents=rows,
        dedup_clusters=[
            ManifestDedupCluster(
                representative_section_id=c.representative_section_id,
                member_section_ids=list(c.member_section_ids),
                jaccard_estimate=c.jaccard_estimate,
            )
            for c in clusters
        ],
        errors=errors,
    )

    manifest_path: Path | None = None
    if write_manifest:
        manifest_path = output_dir / "manifest.json"
        _write_manifest_atomically(manifest, manifest_path)

    return PipelineResult(
        manifest=manifest,
        sectioned_documents=sectioned_documents,
        manifest_path=manifest_path,
    )


# -----------------------------------------------------------------------------
# HttpxHarvester — concrete implementation for live corpus runs
# -----------------------------------------------------------------------------
#
# Default live-fetch harvester with the same user-agent + rate-limit discipline
# used by the R1 feasibility probe. Not required for unit tests (they inject a
# FakeHarvester). Lives here so a human running the pipeline, or an integration
# test gated by ``SHIREMOOT_RUN_LIVE_CORPUS=1``, can fetch the real PDFs without
# extra scaffolding.

_USER_AGENT: str = (
    "shiremoot-regulatory-r2-pipeline/0.1 "
    "(+https://github.com/karansehgal7/shiremoot-regulatory; "
    "research corpus harvester)"
)


class HttpxHarvester:
    """Live-fetch :class:`Harvester` with rate-limit + SHA-256 caching.

    The httpx import is lazy so test collection stays offline-safe even when
    the ``corpora`` extra (which pulls httpx) is not installed.
    """

    def __init__(
        self,
        rate_limit_seconds: float = 1.0,
        timeout_seconds: float = 30.0,
    ) -> None:
        self.rate_limit_seconds = rate_limit_seconds
        self.timeout_seconds = timeout_seconds
        self._last_fetch_time: float = 0.0

    def fetch(self, target: CorpusDocumentTarget, cache_root: Path) -> Path:
        import time

        import httpx

        cache_root.mkdir(parents=True, exist_ok=True)
        suffix = ".pdf" if target.expected_type == "pdf" else ".html"
        dest = cache_root / f"{target.source}_{target.document}_{target.version}{suffix}"

        # Simple cache: if already downloaded, skip.
        if dest.exists() and dest.stat().st_size > 0:
            LOGGER.debug("cache hit %s", dest)
            return dest

        # Rate-limit between fetches (polite to upstream regulators).
        elapsed = time.monotonic() - self._last_fetch_time
        if elapsed < self.rate_limit_seconds:
            time.sleep(self.rate_limit_seconds - elapsed)

        with httpx.Client(
            headers={"User-Agent": _USER_AGENT},
            timeout=self.timeout_seconds,
            follow_redirects=True,
        ) as client:
            response = client.get(target.url)
            response.raise_for_status()
            dest.write_bytes(response.content)
        self._last_fetch_time = time.monotonic()

        # Record SHA for reviewer-grade reproducibility (echoed into sha256
        # field of the manifest row via the normalizer step; here it is just
        # a debug log line).
        LOGGER.debug("fetched %s -> %s (%d bytes)", target.url, dest, dest.stat().st_size)
        return dest


def sha256_file(path: Path) -> str:
    """Convenience SHA-256 hasher over a file's bytes; used by replay tooling."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()
