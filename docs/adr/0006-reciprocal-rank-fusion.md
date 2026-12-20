# ADR 0006: Reciprocal rank fusion, and what the evaluation set says about it

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

Two retrievers return ranked candidates: Postgres full-text search (scores from `ts_rank_cd`,
unbounded, query-dependent) and pgvector cosine similarity (bounded, model-dependent). Their
results must become one candidate list for the reranker. The scores are not comparable, and
the evaluation set is small (46 answerable cases), so any method with weights to tune would be
tuned on noise.

## Options considered

1. **Reciprocal rank fusion** (`score = Σ 1 / (k + rank)`, k = 60). Pros: uses ranks only, so
   nothing has to be calibrated; one line of maths; deterministic with an id tie-break. Cons:
   weights both lists equally, so a weak list dilutes a strong one.
2. **Weighted score sum after min-max normalisation.** Pros: can favour the stronger retriever.
   Cons: `ts_rank_cd` has no fixed range and its distribution changes per query; the weights
   would be fitted on 46 cases. Rejected.
3. **No fusion: vector search only.** Pros: simplest; on this corpus the vector stage alone
   reaches recall@5 0.98. Cons: embeddings are known to blur exact identifiers (form numbers,
   paragraph signs, dates), and the corpus is too small to see that failure yet. Rejected for
   now, with a trigger below.

## What the numbers say (docs/experiments.md)

| Stage | recall@5 / MRR | Reading |
|---|---|---|
| lexical | 0.59 / 0.55 | all 19 misses are cross-language cases (English question on a German page or the reverse); within one language lexical recall is 1.00 (21 of 21), across languages 0.24 (6 of 25) |
| vector (bilingual model) | 0.98 / 0.88 | the bilingual embedding model bridges the languages |
| fused (RRF) | 0.87 / 0.66 | equal weighting lets the lexical list push the gold chunk out of the top 5 in 5 cases |
| reranked by stored-embedding cosine | 0.98 / 0.88 | the reranker restores the vector order over the union of both lists |

Fusion lowers the *order* quality, and a reranker that re-scores the union repairs it. What
fusion contributes is *candidates*: the union of two 30-item lists. On this corpus the lexical
list adds no candidate that the vector list misses at k = 30; the value is insurance for the
exact-identifier failure mode of embeddings, bought for one SQL query per question.

## Decision

Reciprocal rank fusion with k = 60 over the two rank lists, top 30, followed by a reranker
that scores the union (ADR-0005). The fused order is never shown to a user; the fused *set* is
what matters.

## Consequences

Easier: no calibration between score scales; a new retriever (for example a BM25 library) is
one more rank list.

Harder: the fused stage looks bad in the table and needs this explanation; a reader who stops
at "fused" would remove it.

Revisit when the eval set passes 200 cases: if the lexical list has still never contributed a
hit that the vector list lacked at k = 30, drop lexical retrieval and this record is superseded.
Revisit earlier if exact-identifier questions (form numbers, paragraph references) are added
and the vector list misses them. A weighted variant of RRF (lexical weight 0.3–0.5) is the
first experiment to run in that case.

## Checkpoint questions

1. *Why does fusion lower recall@5 below the vector stage?* RRF adds `1/(60+rank)` from each
   list. A chunk ranked first by vector and absent from lexical gets 1/61; a chunk ranked fifth
   by vector and first by lexical gets 1/65 + 1/61, more. With a lexical list that is right
   within one language and wrong across languages, the second case happens often enough to move
   five gold chunks out of the top 5.
2. *Why keep lexical search if it adds nothing measurable?* It costs one indexed query, it is
   the only stage that can match an exact identifier the embedding model blurs, and the trigger
   for removing it is written down. Keeping an unmeasured stage without a trigger would be the
   wrong engineering, not keeping it with one.
3. *What would make weighted fusion acceptable?* Enough cases to fit a weight without fitting
   noise, and a held-out split; both are far from 46 cases.
