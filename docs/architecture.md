# Architecture

> Living document, updated in the same pull request as any public interface change.
> Last checked against the code on 2026-12-18.

## Components

| Component | Layer | Where | Responsibility |
|---|---|---|---|
| Crawler | application + adapters | `application/crawl.py`, `adapters/fetcher.py`, `adapters/extraction.py` | fetch allow-listed pages politely, extract heading-pathed sections, hash the content, report failures |
| Indexer | application | `application/index.py` | heading-aware chunking, passage embeddings, upsert of document and chunks; skips unchanged content hashes |
| AskPipeline | application | `application/ask.py` | detect → retrieve → fuse → rerank → gate → generate → verify; `retrieve()` is shared with the evaluator |
| Stores | adapters | `adapters/postgres/`, `adapters/memory.py` | DocumentStore, LexicalSearch and VectorSearch in one class each |
| Providers | adapters | `adapters/embedders.py`, `adapters/rerankers.py`, `adapters/llm.py` | local ONNX models (fastembed), Cohere trial, Mistral / Groq / Ollama, fakes for tests |
| Citation verifier | domain | `domain/citations.py` | quotes are substrings of the cited chunk, numbers appear literally, overlap as fallback |
| Refusal gate | domain | `domain/gate.py` | threshold decision; threshold sweep used to calibrate it |
| Checklist engine | domain | `domain/checklist.py`, `rules/checklist.yaml` | rules-as-data evaluated into dated steps |
| Evaluator | application | `application/evaluate.py`, `evals/cases.yaml` | recall@k and MRR per stage, refusal accuracy, misses, threshold sweep |
| API and CLI | entrypoints | `entrypoints/api.py`, `entrypoints/cli.py`, `entrypoints/container.py`, `entrypoints/settings.py` | FastAPI (`/healthz`, `/`, `/ask`, `/checklist`), Typer commands, composition root, settings |

## Request path (`POST /ask`, `navigator ask`)

```mermaid
flowchart LR
  q[question] --> d[detect language]
  d --> lex["lexical: OR tsquery on tsv_de / tsv_en, 30"]
  d --> vec["vector: embed question, cosine on HNSW, 30"]
  lex --> rrf["reciprocal rank fusion k=60, top 30"]
  vec --> rrf
  rrf --> rr["rerank question x chunk, keep 5"]
  rr --> gate{"top score >= threshold?"}
  gate -- no --> ref1["Refusal: no_sufficient_source + where to ask"]
  gate -- yes --> gen["LLM: JSON sentences with citations and quotes"]
  gen --> ver["verify every sentence against its cited chunks"]
  ver -- none left --> ref2["Refusal: citations_unverified"]
  ver -- some left --> ans["Answer: supported sentences + 5 sources"]
```

1. **Detect language.** A stop-word vote decides DE or EN; it selects the full-text search
   configuration and the language of the refusal text.
2. **Retrieve.** Lexical: the question's meaningful words joined with OR into a `tsquery`,
   ranked by `ts_rank`, 30 candidates. Vector: the question embedded with the same model as the
   passages, cosine distance on the HNSW index, 30 candidates.
3. **Fuse.** Reciprocal rank fusion with k=60 over the two rank lists; ties broken by chunk id so
   the order is deterministic; top 30 kept.
4. **Rerank.** The reranker re-scores the fused candidates and keeps the best 5. Default:
   cosine between the question embedding and the chunk embeddings already stored in Postgres
   (one SQL lookup through the `similarities` port method); optional: a local cross-encoder
   (2.7 s per pair on a laptop CPU) or Cohere; tests: word overlap.
5. **Gate.** If the best reranked score is below the threshold the pipeline stops with a
   refusal that names the authorities to ask. The threshold is read off the evaluation sweep.
6. **Generate.** The system prompt demands JSON `{"sentences": [{"text", "citations",
   "quotes"}]}`. Sources are passed as `<source id url heading>` elements and declared to be
   data, not instructions.
7. **Verify.** Each sentence's quotes must be substrings of the cited chunks after normalisation,
   every number in the sentence must appear literally in the cited evidence, and without quotes
   a word-overlap floor applies. Unsupported sentences are dropped; if none remain the result is
   a refusal.

## Ingestion path (`navigator crawl`)

allow-list → fetch (robots.txt, two seconds per host, descriptive user agent, host re-checked
after redirects) → extract sections with heading paths → `Document` with SHA-256 content hash →
chunk (at most 300 words, at least 40, split at sentences, small sections merged backwards) →
embed `heading path + text` → upsert document and chunks in one transaction. An unchanged hash
skips the page.

## Data model (Postgres)

`documents(url, title, language, content_hash, fetched_at)` and
`chunks(chunk_id, document_url, position, heading_path text[], text, embedding vector(N),
tsv_de, tsv_en)` where the two `tsvector` columns are generated from `text` with the `german`
and `english` configurations. Indexes: GIN on each `tsvector`, HNSW (cosine) on `embedding`,
B-tree on `document_url`. `N` is fixed per schema; a new embedding model needs
`navigator init-db --recreate`.

## Dependency rule

`domain` ← `application` ← `adapters` ← `entrypoints`. Enforced by two import-linter contracts
in `pyproject.toml`: a layers contract, and a forbidden contract that keeps fastapi, starlette,
uvicorn, typer, psycopg, pgvector, sqlalchemy, httpx, requests, boto3, bs4, fastembed and
pydantic-settings out of `domain` and `application`. `make arch` runs it; CI fails on a break.

## Patterns used (name, place, why)

- **Pipeline of stages** — `AskPipeline`: each stage is a method that can short-circuit into a
  refusal; stages are methods, not classes, because six stages share one config.
- **Ports and adapters** — `application/ports.py` Protocols; one adapter class per external
  system; the in-memory index and the fake LLM are adapters too, which is what makes unit tests
  fast and deterministic.
- **Composition root** — `entrypoints/container.py` is the only module that maps settings to
  concrete classes.
- **Interpreter** — `domain/checklist.py` evaluates YAML rules; the language model does not
  compute dates.
- **Rank fusion over score fusion** — `domain/fusion.py`; rank-based so `ts_rank` and cosine
  never need calibrating against each other.

## Patterns deliberately not used

- **No agent or RAG framework.** Every stage must be measurable and explainable; the pipeline is
  a few hundred lines (ADR-0010).
- **No async.** Reranking and embedding are CPU-bound; FastAPI runs the synchronous handlers in
  its thread pool. Revisited when the LLM call dominates under concurrent load.
- **No caching or tracing decorators yet.** An earlier draft of this document promised
  `CachingEmbedder` and `TracingRetriever`; with 51 chunks nothing needed them, so they do not
  exist. `RetrievalTrace` plus the evaluator's miss list is the debugging tool today.
- **No fine-tuning.** Retrieval quality, not model weights, is the lever at this scale.
- **No microservices.** One deployable with a CLI; the crawler is a command, not a service.
- **No user data.** Questions are not stored; the API has no accounts.
