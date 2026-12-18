"""Postgres implementation of DocumentStore, LexicalSearch and VectorSearch.

One class implements three ports because they share a connection pool and a schema; the
use cases still only see the port they ask for. Queries are parameterised; the only composed
identifier is the tsvector column chosen by language.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from pgvector.psycopg import register_vector
from psycopg import Connection, sql
from psycopg.rows import tuple_row
from psycopg_pool import ConnectionPool

from navigator.adapters.postgres.query import or_query
from navigator.adapters.postgres.schema import initialise, reset
from navigator.domain.models import Chunk, Document, Language, ScoredChunk

_TS_CONFIG = {Language.DE: "german", Language.EN: "english"}
_TS_COLUMN = {Language.DE: "tsv_de", Language.EN: "tsv_en"}


class PostgresIndex:
    def __init__(
        self, conninfo: str, *, dimension: int, min_size: int = 1, max_size: int = 4
    ) -> None:
        self._dimension = dimension
        self._pool: ConnectionPool[Connection[Any]] = ConnectionPool(
            conninfo,
            min_size=min_size,
            max_size=max_size,
            configure=_configure,
            open=True,
        )

    def initialise_schema(self) -> None:
        with self._pool.connection() as conn:
            initialise(conn, dimension=self._dimension)

    def reset_schema(self) -> None:
        """Drop and recreate the tables. Needed when the embedding dimension changes."""
        with self._pool.connection() as conn:
            reset(conn)
            initialise(conn, dimension=self._dimension)

    def close(self) -> None:
        self._pool.close()

    # ---------------------------------------------------------------- DocumentStore
    def upsert(
        self, document: Document, chunks: Sequence[Chunk], embeddings: Sequence[Sequence[float]]
    ) -> None:
        if len(chunks) != len(embeddings):
            raise ValueError("chunks and embeddings must have the same length")
        with self._pool.connection() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents (url, title, language, content_hash, fetched_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (url) DO UPDATE SET
                    title = EXCLUDED.title, language = EXCLUDED.language,
                    content_hash = EXCLUDED.content_hash, fetched_at = EXCLUDED.fetched_at
                """,
                (
                    document.url,
                    document.title,
                    document.language.value,
                    document.content_hash,
                    document.fetched_at,
                ),
            )
            cur.execute("DELETE FROM chunks WHERE document_url = %s", (document.url,))
            cur.executemany(
                """
                INSERT INTO chunks (chunk_id, document_url, position, heading_path, text, embedding)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                [
                    (c.chunk_id, c.document_url, c.position, list(c.heading_path), c.text, list(e))
                    for c, e in zip(chunks, embeddings, strict=True)
                ],
            )

    def content_hash(self, url: str) -> str | None:
        with self._pool.connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT content_hash FROM documents WHERE url = %s", (url,))
            row = cur.fetchone()
        return str(row[0]) if row else None

    def list_urls(self) -> list[str]:
        with self._pool.connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT url FROM documents ORDER BY url")
            return [str(r[0]) for r in cur.fetchall()]

    def count_chunks(self) -> int:
        with self._pool.connection() as conn, conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM chunks")
            row = cur.fetchone()
        return int(row[0]) if row else 0

    # ---------------------------------------------------------------- LexicalSearch
    def search_lexical(self, query: str, language: Language, *, limit: int) -> list[ScoredChunk]:
        statement = sql.SQL(
            """
            SELECT chunk_id, document_url, position, heading_path, text,
                   ts_rank_cd({column}, q) AS score
            FROM chunks, websearch_to_tsquery({config}, %s) AS q
            WHERE {column} @@ q
            ORDER BY score DESC, chunk_id
            LIMIT %s
            """
        ).format(
            column=sql.Identifier(_TS_COLUMN[language]), config=sql.Literal(_TS_CONFIG[language])
        )
        with self._pool.connection() as conn, conn.cursor(row_factory=tuple_row) as cur:
            cur.execute(statement, (or_query(query), limit))
            rows = cur.fetchall()
        return [_scored(row, "lexical") for row in rows]

    # ---------------------------------------------------------------- VectorSearch
    def search_vector(self, embedding: Sequence[float], *, limit: int) -> list[ScoredChunk]:
        with self._pool.connection() as conn, conn.cursor(row_factory=tuple_row) as cur:
            cur.execute(
                """
                SELECT chunk_id, document_url, position, heading_path, text,
                       1 - (embedding <=> %s::vector) AS score
                FROM chunks
                ORDER BY embedding <=> %s::vector, chunk_id
                LIMIT %s
                """,
                (list(embedding), list(embedding), limit),
            )
            rows = cur.fetchall()
        return [_scored(row, "vector") for row in rows]

    def similarities(
        self, embedding: Sequence[float], chunk_ids: Sequence[str]
    ) -> dict[str, float]:
        if not chunk_ids:
            return {}
        with self._pool.connection() as conn, conn.cursor(row_factory=tuple_row) as cur:
            cur.execute(
                "SELECT chunk_id, 1 - (embedding <=> %s::vector) FROM chunks "
                "WHERE chunk_id = ANY(%s)",
                (list(embedding), list(chunk_ids)),
            )
            rows = cur.fetchall()
        return {str(cid): float(score) for cid, score in rows}


def _configure(conn: Connection[Any]) -> None:
    """Run on every new pooled connection. The extension must exist before the vector type
    can be registered, and the first connection of a fresh database is exactly the one that
    creates it; IF NOT EXISTS makes this a no-op everywhere else."""
    conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
    conn.commit()
    register_vector(conn)


def _scored(row: tuple[Any, ...], source: str) -> ScoredChunk:
    chunk_id, document_url, position, heading_path, text, score = row
    chunk = Chunk(
        chunk_id=str(chunk_id),
        document_url=str(document_url),
        heading_path=tuple(str(h) for h in heading_path),
        text=str(text),
        position=int(position),
    )
    return ScoredChunk(chunk, float(score), source)
