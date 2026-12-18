# Journal

One entry per session. Five lines: the concept of the session, what was built, what was broken
on purpose or by accident and what happened, checkpoint result, open question.

## 2026-11-17 — session 0 (scaffold)

- Concept: in a RAG system the evaluation set is the specification; retrieval quality is measured, not felt.
- Built: repository skeleton with layer boundaries, CI, pre-commit. No retrieval code yet.
- Broke: nothing yet.
- Checkpoint: not taken. Next session: write the evaluation cases before any code.
- Open question: how many unanswerable cases are needed before a refusal threshold is meaningful?

## 2026-12-18 — session 1 (sources and evaluation set)

- Concept: a gold source at URL level is stable across chunker changes; verbatim gold quotes are
  the ground truth that a later faithfulness metric will need.
- Built: `sources/allowlist.yaml` with 8 pages on 4 official hosts; `evals/cases.yaml` with 53
  cases (46 answerable incl. German-term, multi-hop and injection; 7 unanswerable).
- Broke: make-it-in-germany.com answered the crawler with a Radware "verifying your browser"
  page. The source was dropped instead of worked around; the gap is in ADR-0002.
- Checkpoint: pending (explain the case categories and why unanswerable cases matter).
- Open question: with 7 unanswerable cases, how coarse is refusal accuracy? (Answer so far: one
  case is 0.14; the sweep reports shares, not a single score.)

## 2026-12-18 — session 2 (domain, application, adapters)

- Concept: ports as Protocols let the whole pipeline run on fakes (hash embedder, overlap
  reranker, in-memory index, fake LLM) so unit tests are deterministic and fast.
- Built: chunking, fusion, gate, citations, allow-list, checklist interpreter; ask pipeline,
  crawler, indexer, evaluator; HTTP adapters with MockTransport tests; FastAPI and Typer.
- Broke: a mixed-language test (German source, English answer) failed overlap-based citation
  checking. Verification was redesigned around verbatim quotes with a literal-number rule
  (ADR-0008); overlap is now only the fallback.
- Checkpoint: pending.
- Open question: how often does a real model paraphrase without quoting, and how many true
  sentences does the verifier drop because of it?

## 2026-12-18 — session 3 (Postgres)

- Concept: full-text search and pgvector in one store make the upsert of a document and its
  chunks one transaction, and let integration tests run against the real image.
- Built: schema with generated `tsvector` columns and an HNSW index; `PostgresIndex`;
  Testcontainers integration tests; `init-db --recreate` for dimension changes.
- Broke: `type "vector" does not exist` because `register_vector` ran before the extension
  existed; fixed by creating the extension in the pool's connect hook. Then lexical recall@5 was
  0.09: `websearch_to_tsquery` joins with AND. An OR query lifted it to 0.59 (ADR-0004).
- Checkpoint: pending.
- Open question: is `ts_rank` good enough, or does BM25 matter at this scale? (Only the eval set
  can say; a `rank_bm25` row is the experiment.)

## 2026-12-18 — session 4 (local models and calibration)

- Concept: a stage earns its place only if the table says so. Fusion with a weak lexical
  retriever can lower recall below the vector stage alone; a reranker can throw a gain away.
- Built: fastembed adapters; the bilingual jina embedding model (vector recall@5 0.46 → 0.98);
  a cross-encoder reranker; a threshold sweep in the evaluator so the refusal threshold is read
  off data (ADR-0007); a `CosineReranker` that re-scores the fused candidates with the stored
  embeddings (reranked recall@5 0.98, a 2.5-minute evaluation); Dockerfile and compose `app`
  profile.
- Broke: with the strong embeddings, the word-overlap reranker pulled recall@5 back from 0.87
  (fused) to 0.61 (reranked). The cross-encoder measured 2.7 s per pair on the laptop CPU, over
  a minute per question, so it cannot be the serving default. The inherited threshold 0.35 let
  5 of 7 unanswerable questions through on the cosine scale; the sweep moved it to 0.45.
- Checkpoint: pending (explain the fused < vector result from `docs/experiments.md`).
- Open question: the cross-encoder buys MRR 0.93 against 0.88 and a perfect refusal score on 7
  cases, for 80 s per question on CPU. Is a smaller multilingual cross-encoder or the Cohere
  trial the right reranker for the hosted demo? Measure before deciding.
