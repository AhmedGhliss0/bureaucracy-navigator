"""Schema for the Postgres index: documents, chunks, German and English full-text vectors as
generated columns, and a pgvector column sized to the configured embedder (ADR-0004).

Idempotent on purpose: the same statements run safely on a fresh or existing database.
"""

from __future__ import annotations

from typing import Any

from psycopg import Connection, sql

DDL_STATEMENTS: tuple[sql.SQL | sql.Composed, ...] = (
    sql.SQL("CREATE EXTENSION IF NOT EXISTS vector"),
    sql.SQL(
        """
        CREATE TABLE IF NOT EXISTS documents (
            url           text PRIMARY KEY,
            title         text NOT NULL,
            language      text NOT NULL,
            content_hash  text NOT NULL,
            fetched_at    timestamptz NOT NULL
        )
        """
    ),
)


def chunk_table_ddl(dimension: int) -> tuple[sql.SQL | sql.Composed, ...]:
    """Chunk table and indexes for one embedding dimension."""
    return (
        sql.SQL(
            """
            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id      text PRIMARY KEY,
                document_url  text NOT NULL REFERENCES documents(url) ON DELETE CASCADE,
                position      integer NOT NULL,
                heading_path  text[] NOT NULL,
                text          text NOT NULL,
                embedding     vector({dim}) NOT NULL,
                tsv_de        tsvector GENERATED ALWAYS AS (to_tsvector('german', text)) STORED,
                tsv_en        tsvector GENERATED ALWAYS AS (to_tsvector('english', text)) STORED
            )
            """
        ).format(dim=sql.Literal(dimension)),
        sql.SQL("CREATE INDEX IF NOT EXISTS chunks_document_url_idx ON chunks (document_url)"),
        sql.SQL("CREATE INDEX IF NOT EXISTS chunks_tsv_de_idx ON chunks USING gin (tsv_de)"),
        sql.SQL("CREATE INDEX IF NOT EXISTS chunks_tsv_en_idx ON chunks USING gin (tsv_en)"),
        sql.SQL(
            "CREATE INDEX IF NOT EXISTS chunks_embedding_idx ON chunks "
            "USING hnsw (embedding vector_cosine_ops)"
        ),
    )


def initialise(connection: Connection[Any], *, dimension: int) -> None:
    with connection.cursor() as cur:
        for statement in DDL_STATEMENTS + chunk_table_ddl(dimension):
            cur.execute(statement)
    connection.commit()


def reset(connection: Connection[Any]) -> None:
    """Drop both tables. Used by `init-db --recreate` when the embedder dimension changes."""
    with connection.cursor() as cur:
        cur.execute(sql.SQL("DROP TABLE IF EXISTS chunks"))
        cur.execute(sql.SQL("DROP TABLE IF EXISTS documents"))
    connection.commit()
