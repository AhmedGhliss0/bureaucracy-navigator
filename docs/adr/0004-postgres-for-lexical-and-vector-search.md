# ADR 0004: Postgres for both lexical and vector search

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

Hybrid retrieval needs a lexical index (exact terms, numbers, German compound nouns) and a
vector index (meaning across languages). The corpus is small (tens of pages, hundreds of
chunks), bilingual, and must run for free on a laptop and on a free database tier.

## Options considered

1. **Postgres 16 with generated `tsvector` columns (`german` and `english` configurations) and
   pgvector with an HNSW cosine index.** Pros: one store, one transaction for the upsert of a
   document and its chunks, SQL I can read and explain, free everywhere (Docker locally, Neon
   or similar free tiers remotely), Testcontainers for real integration tests. Cons: Postgres
   full-text search ranks with `ts_rank`, not BM25; the German stemmer is weak on compounds.
2. **OpenSearch or Elasticsearch plus a vector database.** Pros: real BM25, mature analysers.
   Cons: two systems to run and keep consistent, memory hungry, no free hosted tier. Rejected
   at this scale.
3. **In-process libraries (`rank_bm25`, NumPy or FAISS).** Pros: nothing to deploy. Cons: no
   persistence, no concurrent writers, re-embedding on every start. Rejected for the product,
   kept as the `InMemoryIndex` adapter that unit tests and the zero-dependency demo use.

## Decision

Option 1. Each chunk row has `tsv_de` and `tsv_en` generated columns, a GIN index on each, and
an `embedding vector(N)` column with an HNSW index on cosine distance. Lexical search uses the
configuration that matches the detected question language. The dimension `N` is fixed per
schema, so changing the embedding model requires `navigator init-db --recreate`.

The query is built as an **OR** of the question's meaningful words, not the default AND:
`websearch_to_tsquery` with the raw question demands that *every* word matches and gave
recall@5 of 0.09 on the eval set; the OR query gives 0.59 and lets `ts_rank` sort by how many
terms match. The tested helper is `adapters/postgres/query.py`.

## Consequences

Easier: one `docker compose up -d db`; integration tests run against a real pgvector image;
the same SQL runs on any managed Postgres with the extension.

Harder: lexical recall is capped by stemming quality (`Wohnungsgeberbestätigung` is not split
into `Wohnung` and `Bestätigung`); vector search carries those cases. `ts_rank` scores are not
comparable to cosine scores, which is why fusion is rank-based (ADR-0006).

Revisit when the corpus passes roughly 100k chunks, when BM25 ranking is shown to matter on
the eval set, or when a managed vector store is required by a deployment target.

## Checkpoint questions

1. *Why was lexical recall 0.09 before the OR query?* `websearch_to_tsquery` joins terms with
   AND. A ten-word question in which one word is not on the page matches nothing. OR plus
   `ts_rank` turns the same query into "rank by number of matching terms".
2. *Why generated columns instead of computing the `tsvector` at insert time in Python?*
   The database owns the derivation, so the column can never be stale or computed with a
   different configuration than the index expects.
3. *What breaks when the embedding model changes?* The vector column has a fixed dimension.
   The pool's connect hook registers the `vector` type, the store checks the dimension, and
   `init-db --recreate` plus a re-crawl is the documented path (runbook).
