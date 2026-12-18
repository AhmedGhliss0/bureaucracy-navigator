"""In-memory index implementing DocumentStore, LexicalSearch and VectorSearch.

Two jobs: the test double for the pipeline, and a zero-dependency demo mode so that
`navigator ask` works on a laptop without Postgres. Lexical scoring is a simple token-overlap
ratio; it is not BM25 and the README says so.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

from navigator.domain.models import Chunk, Document, Language, ScoredChunk
from navigator.domain.text import content_tokens


@dataclass(slots=True)
class _Entry:
    chunk: Chunk
    embedding: list[float]
    tokens: set[str]


@dataclass(slots=True)
class InMemoryIndex:
    documents: dict[str, Document] = field(default_factory=dict)
    entries: dict[str, _Entry] = field(default_factory=dict)

    def upsert(
        self, document: Document, chunks: Sequence[Chunk], embeddings: Sequence[Sequence[float]]
    ) -> None:
        stale = [c for c, e in self.entries.items() if e.chunk.document_url == document.url]
        for cid in stale:
            del self.entries[cid]
        self.documents[document.url] = document
        for chunk, embedding in zip(chunks, embeddings, strict=True):
            self.entries[chunk.chunk_id] = _Entry(
                chunk, list(embedding), content_tokens(chunk.embedding_text)
            )

    def content_hash(self, url: str) -> str | None:
        document = self.documents.get(url)
        return document.content_hash if document else None

    def list_urls(self) -> list[str]:
        return sorted(self.documents)

    def count_chunks(self) -> int:
        return len(self.entries)

    def search_lexical(self, query: str, language: Language, *, limit: int) -> list[ScoredChunk]:
        del language  # a single tokenizer serves both languages in the in-memory index
        wanted = content_tokens(query)
        if not wanted:
            return []
        scored = [
            ScoredChunk(e.chunk, len(wanted & e.tokens) / len(wanted), "lexical")
            for e in self.entries.values()
        ]
        scored = [sc for sc in scored if sc.score > 0]
        scored.sort(key=lambda sc: (-sc.score, sc.chunk.chunk_id))
        return scored[:limit]

    def search_vector(self, embedding: Sequence[float], *, limit: int) -> list[ScoredChunk]:
        scored = [
            ScoredChunk(e.chunk, _cosine(embedding, e.embedding), "vector")
            for e in self.entries.values()
        ]
        scored.sort(key=lambda sc: (-sc.score, sc.chunk.chunk_id))
        return scored[:limit]

    def similarities(
        self, embedding: Sequence[float], chunk_ids: Sequence[str]
    ) -> dict[str, float]:
        return {
            cid: _cosine(embedding, self.entries[cid].embedding)
            for cid in chunk_ids
            if cid in self.entries
        }


def _cosine(a: Sequence[float], b: Sequence[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0
