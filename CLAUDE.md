# bureaucracy-navigator — repo agreement

Workspace rules apply: `../CLAUDE.md` and `../docs/standards/`. This file adds what is specific here.
Source plan: `../docs/plan/P4 — German Bureaucracy Navigator (RAG) ...md`, trimmed per `../docs/plan/00 — Fast Track ...md`.

## Stack

Python 3.12, FastAPI, pydantic v2, psycopg 3, Postgres 16 with `pgvector` and full-text search
(`german` configuration) on Neon (free plan) and in Docker locally. Embeddings and rerank behind
ports: live demo uses the Cohere trial key (Embed Multilingual v3, Rerank 3.5); CI and local
development use open models on CPU (`intfloat/multilingual-e5-small`, `BAAI/bge-reranker-v2-m3`).
Generation behind a port: Mistral free tier by default, Groq free tier as fallback, Ollama locally.
No LangChain or LlamaIndex (ADR explains when a framework would pay off).

## Layout (hexagonal, enforced by import-linter)

```
src/navigator/domain/        entities, value objects, fusion maths, citation rules, checklist evaluator; no I/O
src/navigator/application/   use cases and ports (Protocols): Retriever, Embedder, Reranker, LlmProvider, DocumentStore
src/navigator/adapters/      Postgres retrieval, Cohere/local embedders and rerankers, Mistral/Groq/Ollama providers, crawler
src/navigator/entrypoints/   FastAPI app, CLI (crawl, index, eval), composition root
tests/unit  tests/integration  tests/evals
evals/cases.yaml             the specification, written before code
sources/allowlist.yaml       official domains and pages
docs/adr docs/architecture.md docs/experiments.md docs/runbook.md docs/journal.md
```

## Commands

`make setup`, `make fmt`, `make lint`, `make type`, `make arch`, `make test`, `make security`,
`make check` (all of the above), `make evals` (step 6), `make run` (step 5).

## Rules specific to this repo

- The evaluation set exists before the first line of retrieval code, and grows with every bug.
- Every retrieval or model change adds a row to `docs/experiments.md` with before/after numbers.
- Source text is passed to the model as data inside delimiters; the prompt says so; injection cases are in the eval set.
- The refusal threshold is chosen from eval data (precision/recall curve), never guessed.
- Checklist logic lives in rules-as-data evaluated by a tested interpreter; the model renders language only.
- No crawling outside `sources/allowlist.yaml`; robots.txt and per-domain rate limits are respected.

## Current step

Step 1: 25–30 official pages for Anmeldung, Blue Card and Krankenkasse in `sources/allowlist.yaml`;
40 evaluation cases in `evals/cases.yaml` across answerable, unanswerable, multi-hop and
German-term categories. Checkpoint: explain the categories and why unanswerable cases matter.
