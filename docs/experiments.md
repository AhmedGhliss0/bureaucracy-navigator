# Experiments

Every retrieval or model change gets a row. Numbers come from `uv run navigator evaluate`
against the Postgres index with the full case set (`evals/cases.yaml`). No row, no merge.

## How to read the table

- **Cases**: answerable / unanswerable. Recall and MRR are over the answerable cases, refusal
  accuracy over the unanswerable ones.
- **R@5 / MRR per stage**: *lexical* = Postgres full-text search alone; *vector* = pgvector
  cosine alone; *fused* = reciprocal rank fusion of both lists; *reranked* = the 5 chunks the
  reranker keeps out of the fused 30. Each stage is scored on its own top 5. A case is a hit
  when any chunk of the gold URL is in that top 5.
- **Refusal acc (thr)**: share of the unanswerable cases whose top reranked score fell below the
  threshold in brackets. Reranker scores live on different scales (word-overlap share,
  cross-encoder probability, cosine similarity), so this column is comparable only within one
  reranker.
- A difference below 0.05 is one or two cases (ADR-0001) and not a conclusion.

## Runs

| # | Date | Change | Cases | lexical R@5 / MRR | vector | fused | reranked | refusal acc (thr) | Notes |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 2026-12-18 | first Postgres run: hash embedder (384 d), word-overlap reranker, `websearch_to_tsquery` on the raw question | 46 / 7 | 0.09 / — | — | — | — | — | AND semantics: one word missing from the page kills the match; other stages not recorded before the fix |
| 1 | 2026-12-18 | OR `tsquery` over the question's meaningful words (ADR-0004) | 46 / 7 | 0.59 / 0.55 | 0.46 / 0.40 | 0.59 / 0.51 | 0.61 / 0.55 | 0.86 (0.35) | baseline for the model experiments; hash embeddings are a bag of words, so this "vector" stage is a lexical method in disguise |
| 2 | 2026-12-18 | embeddings: `jinaai/jina-embeddings-v2-base-de` (768 d, bilingual); schema recreated, 51 chunks re-indexed; overlap reranker kept | 46 / 7 | 0.59 / 0.55 | 0.98 / 0.88 | 0.87 / 0.66 | 0.61 / 0.55 | 0.86 (0.35) | vector recall doubles; fusion with the weaker lexical list lowers recall@5 to 0.87; the overlap reranker re-sorts by shared words and lands where lexical alone does |
| 3 | 2026-12-18 | reranker: `BAAI/bge-reranker-v2-m3-int8` cross-encoder on the fused 30 | 46 / 7 | 0.59 / 0.55 | 0.98 / 0.88 | 0.87 / 0.66 | 0.98 / 0.93 | 1.00 (0.35) | the quality ceiling: same recall as the vector stage, +0.05 MRR over row 4, every unanswerable case refused at 0.35 on its sigmoid scale; 2.7 s per pair, about 80 s per question on a 4-core laptop CPU; the run took 75 minutes |
| 4 | 2026-12-18 | reranker: cosine between the query embedding and the **stored** chunk embeddings (`CosineReranker`, ADR-0005) | 46 / 7 | 0.59 / 0.55 | 0.98 / 0.88 | 0.87 / 0.66 | 0.98 / 0.88 | 0.29 (0.35) · 0.86 (0.45) | restores the vector stage's recall over the union of both lists; the whole evaluation takes 2.5 minutes; the old threshold is wrong on the cosine scale, see the sweep |

## What the rows say

1. **Query construction mattered more than any model.** Row 0 to row 1 is a six-fold gain in
   lexical recall from the semantics of one SQL function.
2. **The bilingual embedding model is the largest single retrieval win** (0.46 to 0.98 recall@5
   on its own). Every one of the 19 lexical misses in rows 1–4 is a cross-language case: an
   English question whose gold page is German, or a German question whose gold page (BAMF,
   BMG) is English. Within one language, lexical recall is 1.00 (21 of 21); across languages it
   is 0.24 (6 of 25, carried by shared names and numbers). Full-text search cannot cross
   languages; the embedding model can.
3. **Fusion is not free.** Reciprocal rank fusion weights both lists equally; when one retriever
   is much weaker, its noise pushes the gold chunk out of the top 5 in 5 of 46 cases. The
   reranker's job is to repair that order. A word-overlap reranker cannot (row 2); a cosine
   re-scoring over the stored embeddings can (row 4). Details in ADR-0006.
4. **The cross-encoder is a quality ceiling, not a serving option, on CPU.** Row 3 buys
   MRR 0.93 against 0.88 and a perfect refusal score on the 7 unanswerable cases, for 2.7 s per
   (question, chunk) pair at 30 candidates on an Intel i5-10300H, about 80 s per question. The
   shipped default is row 4 (ADR-0005); row 3 is what a GPU host or a hosted rerank API would
   restore.
5. **The threshold must follow the score scale.** Row 4 at the inherited 0.35 refused 2 of 7
   unanswerable questions; the sweep below gives 0.45 (ADR-0007).

## Threshold sweep for the shipped configuration (row 4)

`NAVIGATOR_EMBEDDER=local NAVIGATOR_RERANKER=cosine uv run navigator evaluate`, 2026-12-18.

| threshold | answerable kept | unanswerable refused | balanced |
|---|---|---|---|
| 0.05 – 0.15 | 1.00 | 0.14 | 0.57 |
| 0.20 – 0.35 | 1.00 | 0.29 | 0.64 |
| 0.40 | 0.98 | 0.71 | 0.85 |
| **0.45** | **0.96** | **0.86** | 0.91 |
| 0.50 | 0.87 | 1.00 | 0.93 |
| 0.55 | 0.83 | 1.00 | 0.91 |
| 0.60 | 0.70 | 1.00 | 0.85 |
| 0.65 | 0.54 | 1.00 | 0.77 |
| 0.70 | 0.30 | 1.00 | 0.65 |
| 0.75 | 0.11 | 1.00 | 0.55 |
| 0.80 – 0.85 | 0.02 | 1.00 | 0.51 |
| 0.90 – 0.95 | 0.00 | 1.00 | 0.50 |

The tool's balanced-accuracy maximum is 0.50; the configured value is 0.45. ADR-0007 explains
the asymmetry: a wrongly accepted question still faces the generator and the citation verifier,
a wrongly refused one is lost.

## Latency (2026-12-18, Intel i5-10300H, 4 cores, nothing else running)

| Configuration | Measurement |
|---|---|
| model load (`jina-embeddings-v2-base-de`, cached on disk) | 9.5 s |
| row 4: detect + lexical + vector + fusion + cosine re-scoring, 8 questions | median 613 ms, max 952 ms |
| row 3: the same with the cross-encoder, one question, 30 candidates | 80.4 s (2.68 s per pair) |

The LLM call is not included; it depends on the provider. Measured with the script in the
journal entry of the same day; repeat it on the target host before choosing the reranker there.

## Remaining misses in the shipped configuration (row 4, reranked stage)

Row 3 also has exactly one miss at k = 5 (recall 45 of 46); its per-case list was not kept.

- `mh-meldebestaetigung-dann-bluecard-en` — a multi-hop question (registration certificate,
  then Blue Card) with two relevant pages; the gold URL is the second hop. Lexical, vector,
  fused and reranked all miss it at k = 5. Open: multi-hop cases need either two gold URLs
  (any-hit scoring) or a query decomposition step.
