"""
chunking.py
===========

R3 scope: section-boundary-aware chunking.

Each :class:`shiremoot_regulatory.normalize.section_ids.SectionedDocument`
produced by R2 is broken into retrieval chunks keyed by canonical
section-id (``source/document/version/section``). A section whose
rendered token estimate fits in :data:`MAX_TOKENS_PER_CHUNK` becomes
exactly one chunk; longer sections are split on paragraph boundaries
with a sub-chunk suffix (``#0``, ``#1``, …) so the R5 GRPO reward
verifier can still trace every retrieved chunk back to its section.

The provenance invariant is load-bearing: a chunk's ``chunk_id``
MUST reconstruct the SectionedDocument + section via a trivial string
operation. Any chunking strategy that drops provenance is a bug
(not a tradeoff).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final

from shiremoot_regulatory.normalize.section_ids import SectionedDocument

#: Approximate maximum tokens per chunk. The threshold is intentionally
#: conservative relative to BGE-m3's 8192-token window so that the
#: character-to-token heuristic below can under-estimate without pushing
#: chunks past model limits.
MAX_TOKENS_PER_CHUNK: Final[int] = 512

#: Rough characters-per-token ratio for English regulatory prose. Based on
#: empirical observation of GPT/Llama tokenizers on PRA/FCA text (~4 chars
#: per token); fine for chunk-sizing heuristics, not for exact counts.
_CHARS_PER_TOKEN: Final[int] = 4

#: Minimum paragraph characters to treat as a standalone sub-chunk.
_MIN_PARAGRAPH_CHARS: Final[int] = 64

#: Separator between section-id and sub-chunk index in chunk_id.
_SUBCHUNK_SEP: Final[str] = "#"


@dataclass(frozen=True)
class RetrievalChunk:
    """A retrieval chunk keyed by canonical section-id provenance.

    ``chunk_id`` is the primary key; it reconstructs to
    ``section_id#<index>`` for sub-chunked sections or
    ``section_id#0`` for whole-section chunks. Consumers that want
    section-level lookup drop the ``#<index>`` suffix.
    """

    chunk_id: str
    section_id: str
    sub_chunk_index: int
    text: str


def _estimate_tokens(text: str) -> int:
    """Approximate token count via a conservative characters-per-token ratio."""
    return max(1, len(text) // _CHARS_PER_TOKEN)


def _split_section_into_paragraphs(section_text: str) -> list[str]:
    """Split a long section into paragraph-aligned sub-chunks.

    Splits on double newlines; filters empty / near-empty paragraphs so
    noise does not consume embedding slots. Aggregates consecutive
    paragraphs into sub-chunks of at most :data:`MAX_TOKENS_PER_CHUNK`
    tokens so each sub-chunk is a coherent unit rather than a mid-sentence
    cut.
    """
    paragraphs = [
        p.strip() for p in section_text.split("\n\n") if len(p.strip()) >= _MIN_PARAGRAPH_CHARS
    ]
    if not paragraphs:
        return [section_text.strip()]

    sub_chunks: list[str] = []
    buffer: list[str] = []
    buffer_tokens = 0
    for paragraph in paragraphs:
        paragraph_tokens = _estimate_tokens(paragraph)
        if buffer and buffer_tokens + paragraph_tokens > MAX_TOKENS_PER_CHUNK:
            sub_chunks.append("\n\n".join(buffer))
            buffer = [paragraph]
            buffer_tokens = paragraph_tokens
        else:
            buffer.append(paragraph)
            buffer_tokens += paragraph_tokens
    if buffer:
        sub_chunks.append("\n\n".join(buffer))
    return sub_chunks


def chunk_document(document: SectionedDocument) -> list[RetrievalChunk]:
    """Split a SectionedDocument into retrieval chunks keyed by section-id.

    Args:
        document: Output of :func:`shiremoot_regulatory.normalize.section_ids.parse`.

    Returns:
        List of :class:`RetrievalChunk`. Order within the list follows the
        iteration order of ``document.sections`` (typically parse-order);
        callers that need deterministic cross-document ordering must sort
        by ``chunk_id``.
    """
    chunks: list[RetrievalChunk] = []
    for section_path, section_body in document.sections.items():
        section_id = f"{document.source}/{document.document}/{document.version}/{section_path}"
        if _estimate_tokens(section_body) <= MAX_TOKENS_PER_CHUNK:
            chunks.append(
                RetrievalChunk(
                    chunk_id=f"{section_id}{_SUBCHUNK_SEP}0",
                    section_id=section_id,
                    sub_chunk_index=0,
                    text=section_body,
                )
            )
            continue
        for sub_index, sub_text in enumerate(_split_section_into_paragraphs(section_body)):
            chunks.append(
                RetrievalChunk(
                    chunk_id=f"{section_id}{_SUBCHUNK_SEP}{sub_index}",
                    section_id=section_id,
                    sub_chunk_index=sub_index,
                    text=sub_text,
                )
            )
    return chunks


def parse_chunk_id(chunk_id: str) -> tuple[str, int]:
    """Decompose a chunk_id into (section_id, sub_chunk_index).

    Raises :class:`ValueError` if the chunk_id lacks the sub-chunk separator
    or if the index is not a non-negative integer. R5 reward verifiers rely
    on this round-trip being lossless.
    """
    if _SUBCHUNK_SEP not in chunk_id:
        raise ValueError(
            f"chunk_id {chunk_id!r} missing sub-chunk separator "
            f"{_SUBCHUNK_SEP!r}; cannot recover section-id"
        )
    section_id, _, tail = chunk_id.rpartition(_SUBCHUNK_SEP)
    try:
        sub_index = int(tail)
    except ValueError as exc:
        raise ValueError(
            f"chunk_id {chunk_id!r} has non-integer sub-chunk suffix {tail!r}"
        ) from exc
    if sub_index < 0:
        raise ValueError(f"chunk_id {chunk_id!r} has negative sub-chunk index {sub_index}")
    return section_id, sub_index
