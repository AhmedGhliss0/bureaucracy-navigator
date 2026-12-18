# application

**Purpose.** Use cases and the ports they need: ask, crawl, index, evaluate.

**Public interface.** `ask.AskPipeline` (`retrieve`, `ask`), `crawl.Crawler`, `index.Indexer`,
`evaluate.evaluate_retrieval`, the Protocols in `ports.py` (Embedder, Reranker, LlmProvider,
DocumentStore, LexicalSearch, VectorSearch, PageFetcher, SectionExtractor, Clock), `prompts`
(system prompt and source delimiting) and `answer_parsing.parse_llm_answer`.

**Invariants.** Depends only on `domain`. Framework-free: import-linter forbids fastapi,
psycopg, httpx and friends here. A use case receives its ports in the constructor and never
constructs an adapter.

**Gotcha.** `AskPipeline.retrieve` is shared by `ask` and the evaluator so both see exactly the
same ranking. If you add a stage, add it to `RetrievalTrace` too, or the evaluation cannot
measure it.
