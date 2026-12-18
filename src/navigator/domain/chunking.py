"""Heading-aware chunking (ADR-0003).

A chunk never crosses a heading boundary, because on government pages the heading is the
topic ("Fristen", "Gebühren", "Erforderliche Unterlagen") and mixing topics in one chunk is
the main cause of wrong citations. Within a section, paragraphs are packed up to a word
budget; a single oversized paragraph is split at sentence boundaries. Tiny trailing chunks
are merged backwards so that retrieval never returns a two-word fragment.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from navigator.domain.models import Chunk, Section
from navigator.domain.text import split_sentences, word_count

DEFAULT_MAX_WORDS = 300
DEFAULT_MIN_WORDS = 40


def chunk_sections(
    document_url: str,
    content_hash: str,
    sections: Sequence[Section],
    *,
    max_words: int = DEFAULT_MAX_WORDS,
    min_words: int = DEFAULT_MIN_WORDS,
) -> list[Chunk]:
    """Turn extracted sections into retrieval chunks with stable ids.

    Ids are derived from the content hash, so re-indexing an unchanged page produces the
    same ids and an unchanged page never churns the index.
    """
    if max_words <= 0 or min_words < 0:
        raise ValueError("max_words must be positive and min_words non-negative")

    pieces: list[tuple[tuple[str, ...], str]] = [
        (section.heading_path, text)
        for section in sections
        for text in _pack(_paragraphs(section.text), max_words)
    ]

    merged = _merge_small(pieces, min_words)
    return [
        Chunk(
            chunk_id=f"{content_hash[:12]}:{position:04d}",
            document_url=document_url,
            heading_path=heading_path,
            text=text,
            position=position,
        )
        for position, (heading_path, text) in enumerate(merged)
    ]


def _paragraphs(text: str) -> list[str]:
    return [p.strip() for p in text.split("\n") if p.strip()]


def _pack(paragraphs: Iterable[str], max_words: int) -> list[str]:
    """Greedy packing of paragraphs into word-budgeted windows."""
    windows: list[str] = []
    buffer: list[str] = []
    used = 0
    for paragraph in paragraphs:
        count = word_count(paragraph)
        if count > max_words:
            if buffer:
                windows.append("\n".join(buffer))
                buffer, used = [], 0
            windows.extend(_split_long(paragraph, max_words))
            continue
        if used + count > max_words and buffer:
            windows.append("\n".join(buffer))
            buffer, used = [], 0
        buffer.append(paragraph)
        used += count
    if buffer:
        windows.append("\n".join(buffer))
    return windows


def _split_long(paragraph: str, max_words: int) -> list[str]:
    """Split one oversized paragraph at sentence boundaries, never mid-sentence."""
    windows: list[str] = []
    buffer: list[str] = []
    used = 0
    for sentence in split_sentences(paragraph):
        count = word_count(sentence)
        if used + count > max_words and buffer:
            windows.append(" ".join(buffer))
            buffer, used = [], 0
        buffer.append(sentence)
        used += count
    if buffer:
        windows.append(" ".join(buffer))
    return windows


def _merge_small(
    pieces: list[tuple[tuple[str, ...], str]], min_words: int
) -> list[tuple[tuple[str, ...], str]]:
    """Append chunks below the minimum to their predecessor so fragments never stand alone.

    The predecessor keeps its heading path; the merged text is still from the same page, and
    a slightly broader chunk beats a fragment that cannot support any answer.
    """
    merged: list[tuple[tuple[str, ...], str]] = []
    for heading_path, text in pieces:
        if merged and word_count(text) < min_words:
            prev_path, prev_text = merged[-1]
            merged[-1] = (prev_path, prev_text + "\n" + text)
        else:
            merged.append((heading_path, text))
    return merged
