# Runbook

| Failure mode | Symptom | First check | Fix | Escalation |
|---|---|---|---|---|
| Cohere trial quota exhausted | 429 from embed/rerank | provider dashboard usage | switch `EMBEDDER`/`RERANKER` to `local` | — |
| Neon suspended / storage full | connection timeouts, insert errors | Neon console | wait for resume; prune old document versions | — |
| Source page changed layout | recall drops on one topic | compare stored version hash and headings | re-crawl, re-index, re-run evals | — |
| (more at step 8) | | | | |
