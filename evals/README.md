# evals

The evaluation set is the specification: `cases.yaml` was written before the retrieval code
and grows with every bug.

**Cases.** 53 today: 37 answerable, 5 German-term, 2 multi-hop and 2 prompt-injection cases,
each with a `gold_url` and verbatim `gold_quotes` from the official page, plus 7 unanswerable
cases with no gold URL, where the correct behaviour is a refusal.

**Metrics.** `navigator evaluate` prints, per stage (lexical, vector, fused, reranked),
recall@5 and MRR over the answerable cases, refusal accuracy over the unanswerable cases, the
misses by case and stage, and a threshold sweep for the refusal gate. Every run becomes a row
in `docs/experiments.md`. The `gold_quotes` are not scored yet; they are the ground truth for
the planned faithfulness check.

**Rules.** Write cases before code. Add a case for every bug. Never tune on the eval set
without saying so in `docs/experiments.md`. `tests/evals/test_eval_set.py` checks the shape of
the file in CI; the live run needs a populated index (`NAVIGATOR_EVAL_DATABASE_URL`).
