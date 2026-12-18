# evals

The evaluation set is the specification. `cases.yaml` holds the questions, gold sources and
expected behaviour; the harness (step 6) computes recall@5, MRR, faithfulness, citation
precision and refusal accuracy, and CI fails below the thresholds recorded in
`docs/experiments.md`.

Rules: write cases before code; add a case for every bug; never tune on the eval set without
saying so in `docs/experiments.md`.
