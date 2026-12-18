# entrypoints

**Purpose.** HTTP (FastAPI), CLI (crawl, index, eval) and the composition root.

**Public interface.** `api:app`, `cli:main`, `container.build()`.

**Invariants.** The only layer allowed to read settings and construct adapters. Request and
response models are defined here, never reused as domain types.

**Gotcha.** Keep handlers thin: parse, call a use case, serialise. Logic in a handler cannot be
tested without HTTP.
