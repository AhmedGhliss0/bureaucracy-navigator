# Architecture decision records

Template: [`0000-template.md`](0000-template.md). One record per decision, each with at least
one rejected option and three checkpoint questions with answers.

**Lifecycle.** A record is `proposed` when drafted (with Claude) and becomes `accepted` when
Ahmed has answered its checkpoint questions in his own words in the teach-back; a superseded
record stays and the new one links back. The status is part of the record header.

## Index

| # | Decision | Status |
|---|---|---|
| [0001](0001-evaluation-set-first.md) | Write the evaluation set before the retrieval code | proposed |
| [0002](0002-allowlisted-crawler-and-extraction.md) | Allow-listed crawler with explicit HTML extraction; bot walls are never circumvented | proposed |
| [0003](0003-heading-aware-chunking.md) | Heading-aware chunking with a parent path | proposed |
| [0004](0004-postgres-for-lexical-and-vector-search.md) | Postgres for both lexical (FTS, OR query) and vector (pgvector) search | proposed |
| [0005](0005-retrieval-providers-under-zero-cost.md) | Retrieval providers under the zero-cost rule: local bilingual models by default | proposed |
| [0006](0006-reciprocal-rank-fusion.md) | Reciprocal rank fusion, and what the eval set says about it | proposed |
| [0007](0007-refusal-threshold-from-the-sweep.md) | Refusal threshold read off the evaluation sweep | proposed |
| [0008](0008-citation-verification-by-verbatim-quotes.md) | Citation verification by verbatim quotes and literal numbers | proposed |
| [0009](0009-checklist-as-rules-as-data.md) | Checklists from rules-as-data, not from the language model | proposed |
| [0010](0010-plain-python-hexagonal-no-rag-framework.md) | Plain Python with enforced layers instead of a RAG framework | proposed |
| [0011](0011-hosting-under-the-zero-cost-rule.md) | Hosting under the zero-cost rule | proposed |
