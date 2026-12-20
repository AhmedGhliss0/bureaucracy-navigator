# ADR 0007: The refusal threshold is read off the evaluation sweep

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

The pipeline refuses when the best reranked score is below a threshold. The threshold decides
the product's two failure modes: refuse a question the sources do answer, or send a question
the sources do not answer on to the generator. The first scaffold guessed 0.35. Reranker
scores live on different scales (word-overlap share, cross-encoder probability, cosine
similarity), so a guessed number is wrong for all but one of them by construction.

The evaluation set has 46 answerable and 7 unanswerable cases (ADR-0001).

## Options considered

1. **Guess a round number and adjust when users complain.** Rejected: there are no users yet,
   and the number would silently become wrong on every reranker change.
2. **Pick the threshold that maximises balanced accuracy** (mean of "answerable kept" and
   "unanswerable refused") on the sweep. Pros: one reproducible rule, printed by
   `navigator evaluate`. Cons: it weighs a refused answerable case and an accepted
   unanswerable case equally, although they are not equally bad downstream.
3. **Read the sweep and choose with the downstream gates in mind.** An accepted unanswerable
   case still meets two more gates: the generator may return no sentences, and the citation
   verifier drops anything the sources do not support (ADR-0008). A refused answerable case
   has no second chance. So prefer the lowest threshold that still refuses most unanswerable
   cases.

## The sweep (cosine reranker, bilingual embeddings, 2026-12-18)

| threshold | answerable kept | unanswerable refused | balanced |
|---|---|---|---|
| 0.35 (old guess) | 1.00 | 0.29 | 0.64 |
| 0.40 | 0.98 | 0.71 | 0.85 |
| **0.45** | **0.96** | **0.86** | 0.91 |
| 0.50 | 0.87 | 1.00 | 0.93 |
| 0.55 | 0.83 | 1.00 | 0.91 |
| 0.60 | 0.70 | 1.00 | 0.85 |

Full table and the command in `docs/experiments.md`. Between 0.45 and 0.50 the difference is
one unanswerable case (of 7) against four answerable cases (of 46).

## Decision

Option 3. The configured default is **0.45** for the cosine reranker: it keeps 96 % of the
answerable cases and refuses 86 % of the unanswerable ones. `navigator evaluate` keeps printing
the balanced-accuracy maximum (0.50) as a reference; the chosen value and the reason it differs
are written here, not hidden in the tool.

The threshold belongs to a reranker. Changing the reranker or the embedding model means
re-running the sweep and recording a new row before changing the setting.

## Consequences

Easier: the number has a provenance; a pull request that changes it must show a sweep.

Harder: 7 unanswerable cases make the "refused" column move in steps of 0.14; the choice between
0.45 and 0.50 rests on the downstream-gates argument more than on statistics. More unanswerable
cases, especially near-domain ones (tax ID, broadcasting fee), are the cheapest way to make this
decision sharper.

Revisit when the unanswerable set reaches about 20 cases, or on any reranker change.

## Checkpoint questions

1. *Why was 0.35 wrong?* It was chosen for a word-overlap scale. On the cosine scale of the
   bilingual model, unrelated questions still score 0.35–0.50 against the best chunk, so 0.35
   let 5 of 7 unanswerable questions through.
2. *Why not take the balanced-accuracy maximum?* Because the two error types are not symmetric
   in this pipeline: a question that passes the gate wrongly still has to survive generation
   and citation verification; a question refused wrongly is lost. The tool reports the
   symmetric optimum; the record justifies the asymmetric choice.
3. *How would you know the threshold has drifted?* The sweep is part of every evaluation run
   and every run is a row in `docs/experiments.md`; a new embedding model or reranker shows a
   different "kept / refused" pair at 0.45, and the runbook says to re-read the sweep.
