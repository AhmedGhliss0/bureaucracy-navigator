# ADR 0010: Plain Python with enforced layers instead of a RAG framework

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

The pipeline is six stages: detect language, retrieve (lexical and vector), fuse, rerank, gate,
generate, verify. Every stage must be measurable on its own (ADR-0001) and swappable between a
free local model, a trial API and a fake for tests. The code is also a portfolio piece: a
reader must be able to see what I understand, not what a framework hides.

## Options considered

1. **LangChain or LlamaIndex.** Pros: fastest first demo, many integrations. Cons: the stages
   that have to be measured are inside abstractions with their own defaults; versions churn;
   debugging means reading framework source; an interviewer learns nothing about me from
   `RetrievalQA.from_chain_type`. Rejected.
2. **Plain Python, hexagonal layout, boundaries enforced by import-linter.** `domain` (pure
   rules: fusion, gate, citations, chunking, checklist) ← `application` (use cases and ports as
   Protocols) ← `adapters` (Postgres, HTTP, models) ← `entrypoints` (FastAPI, CLI, composition
   root). Pros: every stage is a small function with a unit test; fakes implement the same
   Protocols; the forbidden-import contract fails CI when a framework leaks into the core.
   Cons: more files; some code a framework would have given for free (retries, JSON parsing).
3. **One flat script or notebook.** Pros: shortest. Cons: untestable, nothing swappable,
   nothing a recruiter can read as engineering. Rejected.

Two smaller choices sit under the same decision:

- **Synchronous I/O.** psycopg 3 is used synchronously and FastAPI handlers are plain `def`,
  which FastAPI runs in a thread pool. Embedding and reranking are CPU-bound, so `async` would
  add complexity without concurrency; the one network call per request (the LLM) is short
  compared with reranking on CPU.
- **Dataclasses in the domain, pydantic at the edges.** Frozen dataclasses with `slots` for
  entities; pydantic models only where data is parsed (settings, API bodies, YAML rules, LLM
  JSON).

## Decision

Option 2, with the two sub-choices above. The contracts live in `pyproject.toml` under
`[tool.importlinter]`: a layers contract and a forbidden contract that keeps fastapi, psycopg,
httpx, bs4, fastembed and friends out of `domain` and `application`.

## Consequences

Easier: `make arch` is a one-second proof of the architecture; a new provider is one class
against one Protocol; unit tests run in seconds with the in-memory adapter.

Harder: cross-cutting features (tracing, caching) are written by hand as small decorators when
needed, not switched on. Nothing of that exists yet and the architecture document says so.

Revisit for async when the deployment serves concurrent users and the LLM call dominates
latency; the ports are synchronous Protocols, so the change is confined to the adapters and
the handlers. Revisit the framework question if integrations, not understanding, become the
bottleneck.

## Checkpoint questions

1. *Where would you put a cache for embeddings?* In an adapter that wraps an `Embedder` and
   implements the same Protocol; the use case never knows. The composition root decides.
2. *Why is `httpx` forbidden in the application layer when the LLM call is a use-case step?*
   The use case calls `LlmProvider.complete`; which HTTP client fulfils it is an adapter
   detail. The forbidden contract makes that sentence true in CI, not only in a diagram.
3. *What would make you switch to async?* Measured waiting on the LLM under concurrent load.
   Today the request spends its time in the reranker on CPU, where async changes nothing.
