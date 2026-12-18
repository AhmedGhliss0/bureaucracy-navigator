# bureaucracy-navigator

Ask about Anmeldung, the Blue Card or health insurance in English or German and get an answer
built only from official German sources, with the exact paragraph cited for every sentence, or
an honest refusal when the sources do not cover it.

> Status: scaffolding. Step 1 (source map and evaluation set, written before any retrieval code) is next.

## Problem and approach

The rules for moving to Germany are scattered across official sites, mostly in German, and
generic chatbots answer confidently from memory. This service retrieves from an allow-list of
official pages, fuses lexical and vector search, reranks, refuses below a measured confidence
threshold, generates with numbered sources, and verifies every citation before answering. A
deterministic rules engine produces personal checklists with deadlines; the language model only
renders text. Out of scope: legal advice, non-official sources, storing user data.

## Demo

Recording and live link will be added at step 8.

## Pipeline

```mermaid
flowchart LR
  q[Question DE/EN] --> lang[Language detect]
  lang --> lex[Postgres FTS german]
  lang --> vec[pgvector]
  lex --> rrf[Reciprocal rank fusion]
  vec --> rrf
  rrf --> rr[Rerank top 30 → 5]
  rr --> gate{Score ≥ threshold?}
  gate -- no --> refuse[Refusal + where to ask]
  gate -- yes --> gen[Grounded generation\nnumbered sources, JSON]
  gen --> ver[Citation verifier]
  ver --> ans[Answer with paragraph citations]
```

## Run it in five minutes

Will be filled in at step 3, when the lexical baseline runs locally with Docker.

## Numbers

| Metric | BM25 | Vector | Hybrid | Hybrid + rerank |
|---|---|---|---|---|
| recall@5 | — | — | — | — |
| MRR | — | — | — | — |
| faithfulness | | | | — |
| citation precision | | | | — |
| refusal accuracy | | | | — |
| p95 latency | | | | — |

Filled from `docs/experiments.md` as each stage lands. The evaluation set is written first (ADR-0001).

## Decisions

See [`docs/adr/`](docs/adr/). The first ten, in build order, are listed in its README.

## Security and privacy

Sources are quoted to the model as data, never as instructions. Questions are not stored unless
the user opts in to create an evaluation case. No personal data is needed to use the service.
Report issues per [`SECURITY.md`](SECURITY.md).

## What I would do next

1. More topics (tax ID, Rundfunkbeitrag) once recall on the first three is stable.
2. A small NLI model for faithfulness instead of an LLM judge, compared on the same 20 hand-labelled cases.
3. Per-stage tracing exported to a public dashboard.

## Kurzfassung

Ein zweisprachiger Assistent, der Fragen zu Anmeldung, Blauer Karte und Krankenversicherung
ausschließlich aus offiziellen deutschen Quellen beantwortet. Jede Aussage zitiert den genauen
Absatz; liegt kein passender Beleg vor, verweigert das System die Antwort und nennt die
zuständige Stelle. Die Abrufqualität wird mit einem festen Testsatz gemessen und in der CI
erzwungen. Checklisten mit Fristen erzeugt eine deterministische Regel-Engine, nicht das Sprachmodell.
