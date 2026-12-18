# application

**Purpose.** Use cases (ask, crawl, index, evaluate, build checklist) and the ports they need.

**Public interface.** One class or function per use case; `ports.py` with Protocol classes.

**Invariants.** Depends only on `domain`. Framework-free (import-linter). A use case receives
its ports in the constructor; it never constructs an adapter.

**Gotcha.** The `AskPipeline` is a chain of stages that can short-circuit with a refusal. Keep
each stage a small object with one method so evals can swap any stage for a fake.
