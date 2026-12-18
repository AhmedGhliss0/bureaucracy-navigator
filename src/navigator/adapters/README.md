# adapters

**Purpose.** Implement the ports in `application/ports.py` against the outside world:
Postgres, HTTP, model runtimes, YAML files.

**Public interface.** One module per concern, one class per port implementation.

| Module | Classes | Port(s) |
|---|---|---|
| `memory.py` | `InMemoryIndex` | DocumentStore, LexicalSearch (token overlap), VectorSearch (cosine); the test double and the zero-dependency demo |
| `postgres/` | `PostgresIndex` | the same three ports on Postgres 16 with full-text search and pgvector; `schema.py` owns the DDL, `query.py` turns a question into an OR `tsquery` |
| `embedders.py` | `HashEmbedder`, `FastembedEmbedder`, `CohereEmbedder` | Embedder |
| `rerankers.py` | `CosineReranker` (default: stored embeddings, one SQL lookup), `FastembedReranker` (cross-encoder, slow on CPU), `CohereReranker`, `OverlapReranker` (tests) | Reranker |
| `llm.py` | `FakeLlm`, `OpenAICompatibleLlm` (Mistral, Groq), `OllamaLlm` | LlmProvider |
| `fetcher.py` | `HttpxFetcher` (robots.txt, per-host delay, descriptive user agent) | PageFetcher |
| `extraction.py` | `BeautifulSoupExtractor` (HTML to heading-pathed sections) | SectionExtractor |
| `rules_loader.py` | `load_rules` (YAML to checklist `Rule`s) | — |
| `clock.py` | `SystemClock` | Clock |

**Invariants.** May import `domain` and `application`, never `entrypoints`. Every search
adapter returns `ScoredChunk`s sorted by score descending. Network adapters never retry
forever: one retry on 429 or 5xx, then the error surfaces to the caller.

**Gotcha.** Local models (`fastembed`) are an optional extra; their classes are excluded from
coverage and exercised by the evaluation runs, not by unit tests. Changing the embedding model
changes the vector dimension, so the Postgres schema must be recreated
(`navigator init-db --recreate`) and the corpus re-crawled.
