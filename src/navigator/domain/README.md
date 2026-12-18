# domain

**Purpose.** The rules of the product, independent of databases, HTTP and model vendors.

**Public interface.** Entities and value objects, pure functions for reciprocal rank fusion and
score gating, the citation verification contract, the checklist rules interpreter.

**Invariants.** No import of `adapters`, `entrypoints`, or any framework (enforced by
import-linter). No clock, no randomness, no environment access: those come in as arguments.

**Gotcha.** If you need an HTTP client or a database here, you are in the wrong layer; define a
port in `application/ports.py` instead.
