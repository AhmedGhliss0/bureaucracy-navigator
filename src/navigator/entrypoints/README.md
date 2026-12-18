# entrypoints

**Purpose.** The ways in: HTTP (FastAPI), the CLI (Typer) and the composition root that wires
adapters to ports from settings.

**Public interface.** `api:app` (`GET /healthz`, `GET /` demo page, `POST /ask`,
`POST /checklist`), `cli:app` (`init-db`, `crawl`, `ask`, `evaluate`, `checklist`, `serve`),
`container.build(settings)`, `settings.Settings`.

**Invariants.** The only layer that reads environment variables or constructs adapters.
Request and response models are defined here and never reused as domain types.

**Gotcha.** Keep handlers thin: parse, call a use case, serialise. The API lifespan builds one
`Services` object per process; tests override the `get_services` dependency with fakes instead
of patching modules.
