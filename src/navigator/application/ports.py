"""Ports: the interfaces the use cases depend on. Adapters implement them without inheriting.

Why Protocols and not ABCs: an adapter is a port implementation by shape, so a test fake or
a third-party client can satisfy a port without importing anything from this package.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from navigator.domain.models import Chunk, Document, FetchedPage, Language, ScoredChunk, Section


class Embedder(Protocol):
    """Turns text into vectors. Queries and passages may use different prefixes (e5 models)."""

    @property
    def dimension(self) -> int: ...

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]: ...


class Reranker(Protocol):
    """Scores candidate chunks against the query; returns the best `top_k`, highest first."""

    def rerank(self, query: str, chunks: Sequence[Chunk], *, top_k: int) -> list[ScoredChunk]: ...


class LlmProvider(Protocol):
    """One completion call. The pipeline owns the prompt; the adapter owns the transport."""

    def complete(self, *, system: str, user: str) -> str: ...


class DocumentStore(Protocol):
    """Persistence for documents and their chunks with embeddings."""

    def upsert(
        self,
        document: Document,
        chunks: Sequence[Chunk],
        embeddings: Sequence[Sequence[float]],
    ) -> None: ...

    def content_hash(self, url: str) -> str | None: ...

    def list_urls(self) -> list[str]: ...

    def count_chunks(self) -> int: ...


class LexicalSearch(Protocol):
    def search_lexical(
        self, query: str, language: Language, *, limit: int
    ) -> list[ScoredChunk]: ...


class VectorSearch(Protocol):
    def search_vector(self, embedding: Sequence[float], *, limit: int) -> list[ScoredChunk]: ...

    def similarities(
        self, embedding: Sequence[float], chunk_ids: Sequence[str]
    ) -> dict[str, float]:
        """Cosine similarity of the stored embedding of each id to `embedding`.

        Lets a reranker reuse the vectors that are already in the store instead of embedding
        the candidate texts again. Unknown ids are simply absent from the result.
        """
        ...


class PageFetcher(Protocol):
    """Fetches one page politely. Allow-list enforcement happens in the use case, not here."""

    def fetch(self, url: str) -> FetchedPage: ...


class SectionExtractor(Protocol):
    """HTML to (title, sections). Boilerplate removal is the adapter's problem."""

    def extract(self, html: str) -> tuple[str, list[Section]]: ...


class Clock(Protocol):
    def now(self) -> datetime: ...
