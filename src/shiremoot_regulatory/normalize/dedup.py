"""R2.4: near-duplicate section detection via MinHash + LSH.

Takes the ``SectionedDocument`` output of :func:`shiremoot_regulatory.normalize.section_ids.parse`
across a corpus drop and flags sections whose markdown bodies are near-duplicates
of each other, so R3 dense-RAG retrieval does not double-count the same content
and R5-R6 GRPO citation reward is not inflated by redundancy.

Approach (LOCKED in R2.1 design doc; constants match test_thresholds_match_design_doc):
    - 5-gram word shingles (whitespace-split, lowercase, punctuation stripped)
    - 128 MinHash permutations (datasketch default; good precision at ~2% error)
    - Two LSH indexes:
        * Same-source index at Jaccard threshold 0.85 — catches near-duplicates
          within the same regulator (e.g. multiple versions of the same PRA SS,
          or FCA Handbook pages republished with minor wording changes)
        * Cross-source index at Jaccard threshold 0.95 — stricter, because
          regulators legitimately quote each other verbatim (e.g. EBA SREP
          guidelines citing PRA SS1/23 text), and those citations are NOT
          duplicates for retrieval purposes — they are semantically-grounded
          cross-references that the corpus should preserve.
    - Union-find over LSH query hits to build connected-component clusters.
    - Within each cluster, the earliest (by version) section is picked as the
      canonical representative so the manifest + R2.5 enrichment anchor on the
      authoritative first appearance.

Dependencies: datasketch>=1.6 (in [normalize] extras, installed on CI as of
the ci.yml update at 0c5ce7c).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final

from shiremoot_regulatory.normalize.section_ids import SectionedDocument

SHINGLE_SIZE: Final[int] = 5
NUM_PERMUTATIONS: Final[int] = 128
SAME_SOURCE_JACCARD_THRESHOLD: Final[float] = 0.85
CROSS_SOURCE_JACCARD_THRESHOLD: Final[float] = 0.95

# Regex to strip non-word, non-whitespace characters (punctuation) before shingling.
_PUNCT_RE: Final[re.Pattern[str]] = re.compile(r"[^\w\s]+")

# Regex to parse version slugs of the form "vYYYY" or "vYYYY-MM" into
# (year, month) tuples for earliest-representative selection.
_VERSION_RE: Final[re.Pattern[str]] = re.compile(r"^v(\d{4})(?:-(\d{2}))?$")


@dataclass(frozen=True)
class DedupCluster:
    """A cluster of near-duplicate sections flagged by the LSH index.

    Attributes:
        representative_section_id: The ``source/document/version/section``
            string of the cluster's canonical representative (earliest
            version among members; ties broken by lexicographic order of
            the section_id string).
        member_section_ids: All section_ids in the cluster, sorted
            lexicographically. Always includes the representative.
            ``len(member_section_ids) >= 2`` by construction — singleton
            clusters are not returned.
        jaccard_estimate: Mean pairwise MinHash Jaccard estimate between
            the representative and the other members (0.0 to 1.0). Not
            exact Jaccard; use as a proxy for cluster tightness.
    """

    representative_section_id: str
    member_section_ids: tuple[str, ...]
    jaccard_estimate: float


def _shingles(text: str, k: int = SHINGLE_SIZE) -> set[str]:
    """Build k-gram word shingles from ``text``.

    Normalises by lowercasing and stripping punctuation before
    whitespace-splitting. Returns a set of space-joined k-grams.
    For texts with fewer than ``k`` tokens, returns a single-element
    set containing the full normalised text, so very short sections
    still get a MinHash and can cluster with their near-duplicates.
    """
    cleaned = _PUNCT_RE.sub(" ", text.lower())
    tokens = cleaned.split()
    if not tokens:
        return set()
    if len(tokens) < k:
        return {" ".join(tokens)}
    return {" ".join(tokens[i : i + k]) for i in range(len(tokens) - k + 1)}


def _version_sort_key(version: str) -> tuple[int, int]:
    """Parse ``vYYYY`` or ``vYYYY-MM`` into (year, month) for sorting.

    Unparseable versions sort to (0, 0) so unknown versions go first
    and a malformed version slug doesn't crash the clustering.
    """
    match = _VERSION_RE.match(version)
    if match is None:
        return (0, 0)
    year = int(match.group(1))
    month = int(match.group(2)) if match.group(2) else 0
    return (year, month)


def near_dup_clusters(
    sectioned_documents: list[SectionedDocument],
) -> list[DedupCluster]:
    """Flag near-duplicate sections across the corpus.

    Args:
        sectioned_documents: Output of
            :func:`shiremoot_regulatory.normalize.section_ids.parse` on every
            document in a ``corpus-YYYY-MM/`` drop.

    Returns:
        A list of :class:`DedupCluster` for every non-trivial cluster
        (``|members| >= 2``). Singleton sections are not returned. Clusters
        are returned in lexicographic order of representative_section_id
        for deterministic output.
    """
    # Local import keeps datasketch out of the module import surface so
    # test collection doesn't require the normalize extras.
    from datasketch import MinHash, MinHashLSH

    if not sectioned_documents:
        return []

    # Flatten (doc, section_path, body) into per-section records with
    # MinHash signatures. Skip sections that produce no shingles (empty
    # body) so LSH insert doesn't trip.
    section_records: list[tuple[str, str, str, MinHash]] = []
    for doc in sectioned_documents:
        for section_path, body in doc.sections.items():
            shingles = _shingles(body)
            if not shingles:
                continue
            minhash = MinHash(num_perm=NUM_PERMUTATIONS)
            for shingle in shingles:
                minhash.update(shingle.encode("utf-8"))
            section_id = f"{doc.source}/{doc.document}/{doc.version}/{section_path}"
            section_records.append((section_id, doc.source, doc.version, minhash))

    if not section_records:
        return []

    # Build two LSH indexes at the two thresholds. Same-source edges use
    # the looser 0.85; cross-source edges use the stricter 0.95.
    lsh_same = MinHashLSH(
        threshold=SAME_SOURCE_JACCARD_THRESHOLD,
        num_perm=NUM_PERMUTATIONS,
    )
    lsh_cross = MinHashLSH(
        threshold=CROSS_SOURCE_JACCARD_THRESHOLD,
        num_perm=NUM_PERMUTATIONS,
    )
    for section_id, _source, _version, minhash in section_records:
        lsh_same.insert(section_id, minhash)
        lsh_cross.insert(section_id, minhash)

    # Lookup: section_id -> (source, version, minhash)
    sid_to_data: dict[str, tuple[str, str, MinHash]] = {
        sid: (src, ver, mh) for sid, src, ver, mh in section_records
    }

    # Union-find with path compression over the section_ids.
    parent: dict[str, str] = {sid: sid for sid, _, _, _ in section_records}

    def _find(x: str) -> str:
        root = x
        while parent[root] != root:
            root = parent[root]
        # Path compression
        while parent[x] != root:
            parent[x], x = root, parent[x]
        return root

    def _union(a: str, b: str) -> None:
        ra, rb = _find(a), _find(b)
        if ra != rb:
            parent[ra] = rb

    # For each section, query both LSH indexes. Only accept same-source
    # candidates from the same-source index, and only cross-source candidates
    # from the cross-source index.
    for section_id, source, _version, minhash in section_records:
        for cand in lsh_same.query(minhash):
            if cand == section_id:
                continue
            cand_source = sid_to_data[cand][0]
            if cand_source == source:
                _union(section_id, cand)
        for cand in lsh_cross.query(minhash):
            if cand == section_id:
                continue
            cand_source = sid_to_data[cand][0]
            if cand_source != source:
                _union(section_id, cand)

    # Group section_ids by root.
    groups: dict[str, list[str]] = {}
    for sid, _, _, _ in section_records:
        root = _find(sid)
        groups.setdefault(root, []).append(sid)

    # Build DedupCluster for every non-trivial group.
    clusters: list[DedupCluster] = []
    for members in groups.values():
        if len(members) < 2:
            continue
        # Representative = earliest by version, tiebreak by lexicographic sid.
        representative = min(
            members,
            key=lambda sid: (_version_sort_key(sid_to_data[sid][1]), sid),
        )
        rep_mh = sid_to_data[representative][2]
        jaccards = [rep_mh.jaccard(sid_to_data[m][2]) for m in members if m != representative]
        jaccard_estimate = sum(jaccards) / len(jaccards) if jaccards else 1.0
        clusters.append(
            DedupCluster(
                representative_section_id=representative,
                member_section_ids=tuple(sorted(members)),
                jaccard_estimate=jaccard_estimate,
            )
        )

    # Deterministic output order.
    clusters.sort(key=lambda c: c.representative_section_id)
    return clusters
