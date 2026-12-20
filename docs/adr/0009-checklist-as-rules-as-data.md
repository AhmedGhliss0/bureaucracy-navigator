# ADR 0009: Personal checklists from rules-as-data, not from the language model

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

Beyond answering questions, the product should turn a few facts about a person (citizenship,
move-in date, employment start, visa expiry) into a dated checklist: "register your address by
15 March", "apply for the Blue Card from 27 August". A missed deadline has real consequences,
so the date arithmetic must be right every time, and someone who is not a developer must be
able to read and correct a rule.

## Options considered

1. **Let the language model write the checklist from retrieved text.** Pros: fluent, handles
   cases nobody wrote a rule for. Cons: date arithmetic by a language model is wrong often
   enough that nobody may rely on it, the output is not testable, and the same input gives
   different checklists. Rejected.
2. **Hard-coded Python per rule.** Pros: tested, deterministic. Cons: every rule change is a
   code change and a release; a domain reviewer cannot read it.
3. **Rules as data (YAML) evaluated by a small, tested interpreter.** A rule has conditions
   over facts (`citizenship in [non_eu]`, `residence_title == national_visa`), a step template, a deadline
   (`fact + N days`) and the official source URL. Pros: deterministic, property-testable,
   reviewable as text, each step carries its source. Cons: no rule, no step; the vocabulary of
   facts has to be designed.

## Decision

Option 3. `rules/checklist.yaml` holds the rules (four today: address registration, health
insurance, Blue Card from a national visa, employer change on a Blue Card);
`domain/checklist.py` evaluates them with an eight-operator condition language and date offsets;
facts arriving as strings (CLI, JSON) are coerced by one tested function. The language model is
not involved in v1; a later version may render a step into prose from a fixed template.

## Consequences

Easier: a rule is a unit test away from being trusted; the API and CLI share the interpreter;
a reviewer can diff a rule change.

Harder: rules go stale when the law changes. Each rule names its source URL so the crawler's
change detection (ADR-0002) can flag "the page behind this rule changed" in a later iteration.
Only four rules exist; the value is the mechanism, not the coverage.

Revisit if rules need relations between steps (step B only after step A) or jurisdictions
beyond Berlin; then a dependency graph or per-state rule sets are the next design.

## Checkpoint questions

1. *Why is an eight-operator language enough?* Equality, inequality, comparisons, membership and presence
   cover every condition in the source pages so far. A richer language would be a programming
   language without the tooling.
2. *Why coerce facts in the domain and not in the API model?* The CLI and the API both receive
   strings; one function with one test suite means both agree on what "2027-03-01" and "true"
   mean.
3. *What does the model add later?* Phrasing, in the user's language, from a template with the
   computed date inserted. The date never passes through the model.
