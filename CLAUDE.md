# bureaucracy-navigator — repo agreement

Workspace rules apply: `../CLAUDE.md` and `../docs/standards/`. This file adds what is specific here.
Source plan: `../docs/plan/P4 — German Bureaucracy Navigator (RAG) ...md`, trimmed per `../docs/plan/00 — Fast Track ...md`.

## Stack

Python 3.12 with uv; FastAPI and pydantic v2 at the edges, frozen dataclasses inside; psycopg 3
with a connection pool; Postgres 16 with `pgvector` (HNSW, cosine) and full-text search
(`german` and `english` generated columns) in Docker locally and on a free managed Postgres for
the demo. Retrieval providers behind ports: the bilingual `jinaai/jina-embeddings-v2-base-de`
through fastembed is the default embedder; the default reranker re-scores the fused candidates
by cosine against the stored embeddings (`CosineReranker`); the `BAAI/bge-reranker-v2-m3-int8`
cross-encoder and Cohere are optional; a hash embedder and a word-overlap reranker serve tests.
The refusal threshold (0.45) comes from the sweep in `docs/experiments.md`. Generation
behind a port: Mistral or Groq free tiers, Ollama locally, a fake for tests. No LangChain or
LlamaIndex (ADR-0010 says when a framework would pay off).

## Layout (hexagonal, enforced by import-linter)

```
src/navigator/domain/        models, text, language, chunking, fusion, gate (+ threshold sweep), citations, allowlist, checklist; no I/O
src/navigator/application/   ports (Protocols), ask pipeline, crawl, index, evaluate, prompts, answer parsing
src/navigator/adapters/      memory index, postgres/, embedders, rerankers, llm, fetcher, extraction, rules loader, clock
src/navigator/entrypoints/   settings, container (composition root), api (FastAPI), web (demo page), cli (Typer)
tests/unit  tests/integration (Testcontainers pgvector)  tests/evals (shape test + optional live run)
evals/cases.yaml             53 cases, the specification, written before the retrieval code
sources/allowlist.yaml       8 official pages on 4 hosts
rules/checklist.yaml         4 checklist rules
docs/adr docs/architecture.md docs/experiments.md docs/runbook.md docs/journal.md
```

## Commands

`make setup`, `make fmt`, `make lint`, `make type`, `make arch`, `make test`, `make test-all`,
`make security`, `make check` (all gates), `make db-up`, `make crawl`, `make evals`, `make run`,
`make docker-build`. The CLI is `uv run navigator --help`.

## Rules specific to this repo

- The evaluation set exists before the first line of retrieval code and grows with every bug.
- Every retrieval or model change adds a row to `docs/experiments.md` with before and after numbers.
- Source text is passed to the model as data inside `<source>` elements; the prompt says so;
  injection cases are in the eval set.
- The refusal threshold is chosen from the evaluation sweep (`navigator evaluate`), never guessed.
- Checklist logic lives in rules-as-data evaluated by a tested interpreter; the model renders language only.
- No crawling outside `sources/allowlist.yaml`; robots.txt and per-host delays are respected;
  bot walls are never circumvented (the source is dropped and the gap documented).
- Unit tests use an invented corpus (`tests/conftest.py`); the repository ships no third-party text.

## Current step

Step 8 of the plan: documentation, container, hosting. Done: eval set, crawler, chunking,
Postgres hybrid retrieval, local models measured, citation verification, checklist engine, API,
CLI, Dockerfile, ADR-0001 to 0011 drafted. Open: ADR statuses move to `accepted` after Ahmed's
teach-back; the Hugging Face Space; the demo recording; the first GitHub push and green badges.
Checkpoint: explain, from `docs/experiments.md`, why the fused stage scores below the vector
stage and what the reranker changes.
