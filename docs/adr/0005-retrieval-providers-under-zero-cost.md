# ADR 0005: Retrieval providers under the zero-cost rule

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

Three model roles sit behind ports: the embedder, the reranker and the generator. The rules:
zero spend, no card, CPU only (a 4-core laptop today, a 2-vCPU free host tomorrow), German and
English questions over German and English pages. Every candidate had to earn its place on the
evaluation set (ADR-0001); the rows are in `docs/experiments.md`.

## Options considered

**Embedder**

1. Hash bag-of-words (384 d): deterministic, no model. recall@5 0.46 alone. Kept as the test
   double; it cannot bridge languages.
2. `intfloat/multilingual-e5-small` (118M parameters, 384 d): fast, multilingual. Not measured
   yet; the first candidate if a 2-vCPU host proves too slow for option 3.
3. **`jinaai/jina-embeddings-v2-base-de`** (768 d, German–English bilingual, 8k context) through
   fastembed (ONNX, CPU): recall@5 0.98, MRR 0.88 alone. Chosen. Query embedding 0.25 s on the
   laptop.
4. Cohere Embed Multilingual v3 (trial key): strong, but every evaluation run spends monthly
   quota and needs the network. Adapter kept; not the default.

**Reranker**

1. Word overlap: a test double. With strong embeddings it destroys recall (0.87 → 0.61).
2. **`BAAI/bge-reranker-v2-m3-int8`** cross-encoder (568M parameters): recall@5 0.98, MRR 0.93,
   every unanswerable case refused at 0.35. Cost: 2.7 s per (question, chunk) pair, about 80 s
   per question at 30 candidates, 75 minutes for one evaluation run. The int8 build gains
   nothing on a CPU without VNNI instructions (Intel i5-10300H). The quality ceiling, not a
   serving option on CPU.
3. **Cosine against the stored chunk embeddings** (`CosineReranker`): one query embedding plus
   one SQL lookup of the candidates' similarities. recall@5 0.98, MRR 0.88; refuses 86 % of the
   unanswerable cases at the threshold read off the sweep (0.45). Chosen as the default: the
   whole evaluation runs in 2.5 minutes and a question costs well under a second after the
   model is loaded.
4. Cohere Rerank 3.5 (trial key): fast and multilingual, network and quota. Adapter kept for the
   hosted demo if a cross-encoder-grade ranking is wanted there.

**Generator**

1. Mistral free tier (La Plateforme) and Groq free tier through one OpenAI-compatible adapter;
   both without a card. 2. Ollama for a fully local run. 3. A fake that returns no sentences,
   so the pipeline refuses honestly in tests and in a demo without a key. A Bedrock or OpenAI
   adapter would be one more class against the same port.

## Decision

Default: option 3 embedder, option 3 reranker, fake generator until a key is configured. The
cross-encoder stays in the code and in the table as the ceiling that a GPU host or a hosted
rerank API would restore (+0.05 MRR, perfect refusal on the current 7 cases). Nothing is
removed that a row justified; nothing is default that a row did not.

## Consequences

Easier: the demo runs on a laptop and a free CPU host without any key; a question is answered
in about the time of the LLM call; the evaluation is cheap enough to run on every change.

Harder: the model download (about 1 GB for the embedder) happens on first start; MRR 0.88
instead of 0.93 means the gold chunk is sometimes second or third among the five sources shown,
which the generator still sees. The refusal threshold is tied to the reranker's score scale
(ADR-0007).

Revisit when: a GPU or a paid budget exists (re-enable the cross-encoder, re-run the sweep);
the hosted CPU is too slow for the 768-d model (measure e5-small, row first); the corpus grows
past a few hundred chunks (cosine re-scoring keeps working; the lexical stage's value may then
show, ADR-0006).

## Checkpoint questions

1. *Why is int8 not faster here?* Quantised kernels need VNNI or similar instructions to beat
   fp32; this CPU lacks them, so the int8 model runs through slower paths. The lesson is to
   measure on the target hardware, not to trust the "int8 is 4× faster" rule of thumb.
2. *Is cosine re-scoring just vector search with extra steps?* Over the vector list alone, yes.
   Over the union of the lexical and vector lists it is vector ordering applied to candidates
   the embedding search might not have surfaced; on this corpus that adds nothing measurable,
   and ADR-0006 names the trigger for dropping the lexical list.
3. *How would you serve the cross-encoder if quality mattered more than latency?* Fewer
   candidates (10 instead of 30 cuts the cost by two thirds, with a row to show what recall it
   costs), shorter inputs, or a hosted rerank API; and a GPU turns 80 s into about a second.
