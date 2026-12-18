# Runbook

Written when the failure mode was met or designed for, not after an incident. Commands assume
the repository root and the uv environment (`uv run navigator ...`).

| Failure mode | Symptom | First check | Fix | Escalation |
|---|---|---|---|---|
| Empty or wrong index | every question is refused with `no_sufficient_source` and top score `0.00` | `docker compose exec db psql -U navigator -c "select count(*) from chunks"` | `uv run navigator init-db && uv run navigator crawl` | check that `NAVIGATOR_DATABASE_URL` points at the database you think it does |
| Embedding dimension changed | `expected 768 dimensions, not 384` (or the reverse) on insert or search | compare `NAVIGATOR_EMBEDDER` / `NAVIGATOR_LOCAL_EMBEDDING_MODEL` with the schema | `uv run navigator init-db --recreate && uv run navigator crawl` | the vector column has a fixed dimension by design (ADR-0004) |
| Database not reachable | `connection refused` on port 5440 | `docker compose ps`, `docker compose logs db` | `docker compose up -d db`; if the port is taken, change the host port in `compose.yaml` and `NAVIGATOR_DATABASE_URL` together | — |
| Page disallowed by robots.txt | crawl prints `FAIL <url>: ... 999` | the site's `/robots.txt` | remove the page from `sources/allowlist.yaml`; never bypass | ask the site owner for permission if the page matters |
| Bot wall on a source | crawl succeeds but the page yields no or nonsense sections ("verifying your browser") | open the URL in a browser; compare with the page's file in `data/snapshots/` | remove the source and document the gap (make-it-in-germany.com, ADR-0002); never bypass | — |
| Local model download fails | `fastembed` raises on first start; no network or Hugging Face unreachable | `curl -I https://huggingface.co` | retry; or pre-fill `FASTEMBED_CACHE_PATH` from a machine that has the models; or run degraded with `NAVIGATOR_EMBEDDER=hash NAVIGATOR_RERANKER=overlap` and say so | — |
| LLM provider rate limit | `429` from Mistral or Groq; one retry is built in | provider dashboard | switch `NAVIGATOR_LLM_PROVIDER` to the other free tier, or `ollama` locally; `fake` refuses honestly and keeps retrieval testable | — |
| Model ignores the JSON format | most answers end as `citations_unverified` or `model_found_no_answer` | run `uv run navigator ask "<question>"` and read the refusal reason; try a stronger model | raise `max_tokens` in `GenerationOptions`, switch model; the prompt asks for quotes first | — |
| Source page changed | one topic's eval recall drops; the content hash differs | diff the page's JSON in `data/snapshots/` before and after | re-crawl, re-run `uv run navigator evaluate`, add a case for what broke, add the row to `docs/experiments.md` | if the rule behind a checklist step changed, update `rules/checklist.yaml` too |
| Eval numbers moved with no code change | a row differs from the previous one with no retrieval change | compare case counts, model names and corpus size between the rows | record the model or corpus change in the row; never overwrite a row | — |
| Free hosting asleep | the first request after a pause takes up to a minute | the hosting dashboard | expected on free tiers (ADR-0011); the demo page says so | — |

## Routine operations

- **Re-crawl**: `uv run navigator crawl` (unchanged pages are skipped by content hash).
- **Evaluate**: `uv run navigator evaluate` prints the Markdown row and the threshold sweep;
  paste both into `docs/experiments.md`.
- **Change the refusal threshold**: read the sweep, set `NAVIGATOR_REFUSAL_THRESHOLD`, re-run
  the evaluation, record the row (ADR-0007).
- **Add a source**: add the page under its host in `sources/allowlist.yaml`, crawl, read the
  snapshot to check the extraction, add at least two eval cases for it.
