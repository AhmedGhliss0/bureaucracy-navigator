# Architecture

> Living document. Updated in the same pull request as any interface change.

## Components

| Component | Layer | Responsibility |
|---|---|---|
| Crawler | adapters + CLI | fetch allow-listed pages, HTML → Markdown with headings, content-hash change detection |
| Indexer | application + adapters | heading-aware chunking, FTS vectors and embeddings into Postgres |
| AskPipeline | application | detect → retrieve → fuse → rerank → gate → generate → verify |
| Retrievers | adapters | `LexicalRetriever` (FTS german), `VectorRetriever` (pgvector), composed by `HybridRetriever` |
| Verifier | domain + adapters | every sentence's citation must exist and entail the sentence |
| Checklist engine | domain | rules-as-data → dated steps; the model renders language only |
| API | entrypoints | `/ask`, `/checklist`, `/feedback`, `/healthz` |

## Request path

question → language detect → lexical and vector retrieval in parallel → reciprocal rank fusion →
rerank top 30 to 5 → threshold gate (refuse with "where to ask" links) → generation with numbered
sources and JSON output `{sentences: [{text, citations: [n]}]}` → citation verifier → answer or refusal.

## Dependency rule

`domain` ← `application` ← `adapters` ← `entrypoints`. Enforced by import-linter contracts in
`pyproject.toml`; a violation fails CI.

## Patterns used (name, place, why)

- **Pipeline / Chain of Responsibility**: `AskPipeline` stages, each able to short-circuit with a refusal.
- **Composite**: `HybridRetriever` composes retrievers and is itself a `Retriever`.
- **Decorator**: `CachingEmbedder`, `TracingRetriever` wrap implementations without touching logic.
- **Strategy via ports**: embedders, rerankers and LLM providers are interchangeable behind Protocols.
- **Interpreter**: checklist rules evaluated by a small, tested interpreter.

## Patterns deliberately not used

- No agent framework: the pipeline is a few hundred lines and every stage must be measurable; an ADR names the trigger for adopting one.
- No fine-tuning: retrieval quality, not model weights, is the lever here.
- No microservices: one deployable with a CLI; the crawler is a command, not a service.
