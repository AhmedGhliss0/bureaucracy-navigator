# Architecture decision records

Template: [`0000-template.md`](0000-template.md). Written by Ahmed, challenged by Claude, one per
decision with at least one rejected option.

## To write, in build order

| # | Decision | Step |
|---|---|---|
| 0001 | Evaluation set before retrieval code; categories and metrics | 1 |
| 0002 | Allow-listed crawler: extraction method, change detection, politeness | 2 |
| 0003 | Chunking: heading-aware with parent path vs fixed windows | 3 |
| 0004 | Lexical baseline: Postgres FTS `german` vs OpenSearch | 3 |
| 0005 | Embedding and rerank providers under the zero-cost rule: Cohere trial live, open models in CI | 4 |
| 0006 | Fusion: reciprocal rank fusion vs weighted score sum | 4 |
| 0007 | Refusal threshold chosen from the precision/recall curve | 5 |
| 0008 | Citation verification: NLI model vs strict LLM judge | 6 |
| 0009 | Checklist as rules-as-data with an interpreter | 7 |
| 0010 | Hosting: Hugging Face Space + Neon permanent; Lambda profile via the platform repo | 8 |

## Index

(none accepted yet)
