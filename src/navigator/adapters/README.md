# adapters

**Purpose.** Talk to the outside world on behalf of the ports in `application/ports.py`.

**Public interface.** One module per external system; one class per port implementation.

**Invariants.** May import `domain` and `application`, never `entrypoints`. Every adapter has a
contract test shared with its siblings (all `Retriever`s return `ScoredChunk[]` sorted
descending with comparable ids).

**Gotcha.** Free-tier providers rate-limit hard. Retries with backoff and a circuit breaker live
here, not in the use cases.
