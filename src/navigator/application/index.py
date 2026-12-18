"""Indexing use case: chunk a document, embed the chunks, store both."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from navigator.application.ports import DocumentStore, Embedder
from navigator.domain.chunking import chunk_sections
from navigator.domain.models import Document


@dataclass(slots=True)
class Indexer:
    store: DocumentStore
    embedder: Embedder

    def index(self, document: Document, *, force: bool = False) -> int:
        """Index one document; skip when the stored content hash matches. Returns chunk count."""
        if not force and self.store.content_hash(document.url) == document.content_hash:
            return 0
        chunks = chunk_sections(document.url, document.content_hash, document.sections)
        if not chunks:
            return 0
        embeddings = self.embedder.embed_passages([c.embedding_text for c in chunks])
        self.store.upsert(document, chunks, embeddings)
        return len(chunks)

    def index_many(self, documents: Iterable[Document], *, force: bool = False) -> int:
        return sum(self.index(d, force=force) for d in documents)
