# Bureaucracy Navigator

Grounded answers about moving to Germany (Anmeldung, Blue Card, health insurance), in German or
English, built only from official pages, with the exact paragraph cited for every sentence, and
an honest refusal when the sources do not cover the question.

[![ci](https://github.com/AhmedGhliss0/bureaucracy-navigator/actions/workflows/ci.yml/badge.svg)](https://github.com/AhmedGhliss0/bureaucracy-navigator/actions/workflows/ci.yml)
[![CodeQL](https://github.com/AhmedGhliss0/bureaucracy-navigator/actions/workflows/codeql.yml/badge.svg)](https://github.com/AhmedGhliss0/bureaucracy-navigator/actions/workflows/codeql.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/AhmedGhliss0/bureaucracy-navigator/badge)](https://scorecard.dev/viewer/?uri=github.com/AhmedGhliss0/bureaucracy-navigator)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB.svg)

> Status: works end to end on a laptop (crawl, index, hybrid retrieval, rerank, gate, generate,
> verify, checklist) and is measured on 53 evaluation cases. Public demo: pending (ADR-0011).

## Problem and approach

The rules for newcomers are scattered across official sites, mostly in German, and general
chatbots answer confidently from memory, deadlines included. This service crawls an allow-list
of official pages, fuses full-text and vector search in one Postgres database, re-scores the
candidates (cosine against the stored embeddings by default, a cross-encoder when CPU time
allows), refuses below a threshold read off its own evaluation set, generates with numbered
sources, and verifies every sentence against verbatim quotes before showing it. A
deterministic rules engine turns a few facts into a dated checklist. Out of scope: legal
advice, non-official sources, storing anything about the user.

## Demo

A 30-second recording and the live link follow the hosting step (ADR-0011). Until then, the
five-minute run below is the demo.

## Architecture

```mermaid
flowchart LR
  q[question DE / EN] --> d[detect language]
  d --> lex["Postgres full-text search<br/>OR tsquery, top 30"]
  d --> vec["pgvector cosine<br/>bilingual embeddings, top 30"]
  lex --> rrf["reciprocal rank fusion<br/>k = 60, top 30"]
  vec --> rrf
  rrf --> rr["rerank: cosine (default)<br/>or cross-encoder, keep 5"]
  rr --> gate{"top score ≥ threshold?"}
  gate -- no --> refuse["refusal + where to ask"]
  gate -- yes --> gen["LLM: JSON sentences<br/>with citations and quotes"]
  gen --> ver["verify quotes and numbers<br/>against the cited chunks"]
  ver --> ans["answer: supported sentences + sources"]
```

1. **Ingest.** Allow-listed pages are fetched politely, split into heading-pathed sections,
   chunked (at most 300 words) and stored with a content hash, two full-text vectors and one
   embedding per chunk.
2. **Retrieve.** Full-text search and vector search each return 30 candidates; reciprocal rank
   fusion merges the two rank lists without calibrating their scores.
3. **Rerank and gate.** The fused candidates are re-scored (by default: cosine between the
   question embedding and the chunk embeddings already in Postgres; optionally a cross-encoder)
   and the best five kept; if the top score is below the threshold the pipeline refuses and
   names the authority to ask.
4. **Generate and verify.** The model must return sentences with citations *and* the quotes it
   relied on; a sentence survives only if its quotes are in the cited chunk and its numbers
   appear there literally.
5. **Checklist.** YAML rules (deadline = fact + N days, with the official source) are evaluated
   by a tested interpreter; no model computes a date.

Details: [`docs/architecture.md`](docs/architecture.md). Layers `domain ← application ←
adapters ← entrypoints` are enforced by import-linter in CI.

## Run it in five minutes

Needs Docker and [uv](https://docs.astral.sh/uv/). uv installs Python 3.12 itself.

```bash
git clone https://github.com/AhmedGhliss0/bureaucracy-navigator.git && cd bureaucracy-navigator
uv sync --all-groups --extra local   # dependencies plus the local ONNX model runtime
cp .env.example .env                 # Postgres on localhost:5440, local models, fake LLM
docker compose up -d db              # Postgres 16 with pgvector
uv run navigator init-db
uv run navigator crawl               # 8 official pages -> 51 chunks; the first run downloads ~1 GB of models
uv run navigator evaluate            # the numbers below, measured on your machine
uv run navigator serve               # demo page and API on http://127.0.0.1:8000
```

Answers need a language model. Free options without a card: `NAVIGATOR_LLM_PROVIDER=mistral`
with a free La Plateforme key, `groq` with a free Groq key, or `ollama` with a local model.
With the default `fake` provider the pipeline retrieves and ranks, then refuses with reason
`model_found_no_answer` instead of inventing text.

The checklist needs no model at all:

```bash
uv run navigator checklist --fact moves_to_germany=true --fact citizenship=non_eu \
  --fact residence_title=national_visa --fact visa_expiry=2027-12-26 \
  --fact move_in_date=2027-03-01 --fact employment_start=2027-03-15
```

All targets: `make help`. Everything CI runs: `make check`.

## Numbers

Measured on 2026-12-18 with `navigator evaluate` on 53 cases (46 answerable, 7 unanswerable)
over 8 pages and 51 chunks. Cells are recall@5 / MRR of each stage's own top five.

| Configuration | lexical | vector | fused | reranked | refusal accuracy¹ |
|---|---|---|---|---|---|
| hash embeddings + word-overlap reranker (test doubles) | 0.59 / 0.55 | 0.46 / 0.40 | 0.59 / 0.51 | 0.61 / 0.55 | 0.86 |
| jina-embeddings-v2-base-de + word-overlap reranker | 0.59 / 0.55 | 0.98 / 0.88 | 0.87 / 0.66 | 0.61 / 0.55 | 0.86 |
| jina-embeddings-v2-base-de + bge-reranker-v2-m3 cross-encoder (quality ceiling) | 0.59 / 0.55 | 0.98 / 0.88 | 0.87 / 0.66 | 0.98 / 0.93 | 1.00 |
| **jina-embeddings-v2-base-de + cosine re-scoring (shipped default)** | 0.59 / 0.55 | 0.98 / 0.88 | 0.87 / 0.66 | **0.98 / 0.88** | **0.86** |

¹ At each row's configured threshold: 0.35 on the word-overlap and cross-encoder scales, 0.45
on the cosine scale, read off the sweep in ADR-0007. The cross-encoder costs about 80 s per
question on a 4-core laptop CPU (2.7 s per pair at 30 candidates); the cosine re-scoring is one
SQL lookup against the embeddings already in the database.

| Measure | Value |
|---|---|
| Tests | 82 (77 unit incl. property-based, 3 integration on the real pgvector image, 2 on the eval set) |
| Line coverage | 90 % from the unit tests alone, 94 % with the integration tests; floor 85 % enforced |
| Type checking | mypy `--strict`, 0 errors across 38 modules |
| Architecture | 2 import-linter contracts, 0 violations |
| Latency, shipped config (retrieve + re-score, 8 questions, 4-core laptop CPU, after model load) | median 0.6 s, max 1.0 s |
| Latency, cross-encoder variant (same question, 30 candidates) | 80 s |
| Running cost | 0 € (local models on CPU, free database tier, free LLM tiers) |

Every row with its reading is in [`docs/experiments.md`](docs/experiments.md). The lexical
query alone moved recall@5 from 0.09 to 0.59, and all 19 remaining lexical misses are
cross-language questions; the bilingual embedding model doubled vector recall; fusion with the
weaker lexical list *lowered* recall, and re-scoring the fused candidates by cosine repairs it.

## Decisions

- **Evaluation set before retrieval code**, URL-level gold plus verbatim quotes; rejected:
  build-then-test by hand, model-generated cases. [ADR-0001](docs/adr/0001-evaluation-set-first.md)
- **Postgres for full-text and vector search**, OR query instead of `websearch_to_tsquery`'s
  AND; rejected: OpenSearch plus a vector database. [ADR-0004](docs/adr/0004-postgres-for-lexical-and-vector-search.md)
- **Local bilingual embeddings and cosine re-scoring as the shipped reranker**, the
  cross-encoder kept as the measured quality ceiling; rejected: cross-encoder by default on
  CPU, paid APIs. [ADR-0005](docs/adr/0005-retrieval-providers-under-zero-cost.md)
- **Refusal threshold read off the evaluation sweep** (0.45 on the cosine scale, not the
  guessed 0.35); rejected: a round number, the symmetric optimum. [ADR-0007](docs/adr/0007-refusal-threshold-from-the-sweep.md)
- **Citation verification by verbatim quotes and literal numbers**; rejected: NLI model, LLM
  as judge. [ADR-0008](docs/adr/0008-citation-verification-by-verbatim-quotes.md)

All eleven records, each with a rejected option and checkpoint questions: [`docs/adr/`](docs/adr/).

## Security and privacy

- **Refuses to**: answer when no source clears the threshold; show a sentence it cannot verify;
  fetch outside `sources/allowlist.yaml`; bypass robots.txt or a bot wall (one source was
  dropped for that reason, ADR-0002).
- **Stores**: nothing about users. No accounts, no question log, no cookies on the demo page.
- **Prompt injection**: page text reaches the model as delimited data; two injection cases sit
  in the evaluation set.
- **Supply chain and code**: committed lockfile, pip-audit, gitleaks, trivy, bandit, CodeQL,
  Scorecard, Dependabot; non-root container image. Reporting: [`SECURITY.md`](SECURITY.md).

## What I would do next

1. A weighted fusion experiment and a BM25 row, since the table shows the lexical list diluting
   the vector list.
2. A faithfulness metric on the gold quotes, then a small NLI model as a second gate compared
   on the same cases.
3. The public Space with a recording, and two more topics (tax ID, broadcasting fee) with their
   cases.

## Kurzfassung

Ein zweisprachiger Assistent, der Fragen zu Anmeldung, Blauer Karte und Krankenversicherung
ausschließlich aus offiziellen deutschen Quellen beantwortet. Jede Aussage zitiert den
Absatz, auf den sie sich stützt; das System prüft Zitate und Zahlen wörtlich gegen die Quelle,
bevor es sie anzeigt. Liegt kein ausreichender Beleg vor, verweigert es die Antwort und nennt
die zuständige Stelle. Die Abrufqualität wird mit einem festen Testsatz von 53 Fällen gemessen
und jede Änderung protokolliert. Checklisten mit Fristen erzeugt eine deterministische
Regel-Engine, nicht das Sprachmodell.
