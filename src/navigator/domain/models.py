"""Core domain types. Immutable, framework-free, serialisable by hand.

Why frozen dataclasses: a chunk or a citation that can be mutated after retrieval is a bug
waiting to happen in a pipeline that passes objects between stages.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class Language(StrEnum):
    """Languages the assistant answers in. Sources are German; questions may be either."""

    DE = "de"
    EN = "en"


@dataclass(frozen=True, slots=True)
class Section:
    """A heading path and the text beneath it, as extracted from an official page."""

    heading_path: tuple[str, ...]
    text: str


@dataclass(frozen=True, slots=True)
class Document:
    """One crawled official page at one point in time."""

    url: str
    title: str
    language: Language
    content_hash: str
    fetched_at: datetime
    sections: tuple[Section, ...]


@dataclass(frozen=True, slots=True)
class Chunk:
    """A retrieval unit: part of one section, with its heading path kept for context."""

    chunk_id: str
    document_url: str
    heading_path: tuple[str, ...]
    text: str
    position: int

    @property
    def embedding_text(self) -> str:
        """Heading path is prepended because it is the strongest retrieval signal on
        government pages: the same sentence under "Gebühren" and under "Fristen" means
        different things (ADR-0003)."""
        if not self.heading_path:
            return self.text
        return " > ".join(self.heading_path) + "\n" + self.text


@dataclass(frozen=True, slots=True)
class ScoredChunk:
    """A chunk with the score a retriever or reranker gave it. Higher is better."""

    chunk: Chunk
    score: float
    source: str  # "lexical", "vector", "fusion", "rerank"


@dataclass(frozen=True, slots=True)
class Sentence:
    """One answer sentence, the 1-based source numbers it relies on, and the exact spans
    quoted from those sources. Quotes make verification language-independent: an English
    answer over German sources is checked by span containment, not by word overlap."""

    text: str
    citations: tuple[int, ...]
    quotes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Answer:
    """A grounded answer: every sentence cites at least one of the numbered sources."""

    question: str
    language: Language
    sentences: tuple[Sentence, ...]
    sources: tuple[Chunk, ...]  # index i corresponds to citation number i + 1


@dataclass(frozen=True, slots=True)
class Refusal:
    """The assistant declines to answer and says where to ask instead."""

    question: str
    language: Language
    reason: str
    where_to_ask: tuple[str, ...]
    top_score: float


AskResult = Answer | Refusal


@dataclass(frozen=True, slots=True)
class FetchedPage:
    """Raw result of fetching a URL. HTML is kept for extraction and snapshotting."""

    url: str
    final_url: str
    status_code: int
    html: str
    fetched_at: datetime
