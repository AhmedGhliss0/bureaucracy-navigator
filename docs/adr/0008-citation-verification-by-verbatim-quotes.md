# ADR 0008: Citation verification by verbatim quotes

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

A citation marker after a sentence proves nothing: the model can cite source [2] and state a
deadline that appears nowhere in it. For bureaucratic questions the dangerous errors are
numbers and dates ("within 14 days", "100 euros", "4 months before expiry"). The product
promise is that every sentence shown is supported by the cited paragraph, so support must be
*checked*, not requested in the prompt.

Constraints: zero cost per answer, German and English in the same answer, deterministic enough
to test, and a failure mode that errs towards refusing.

## Options considered

1. **Natural-language-inference model (cross-lingual entailment).** Pros: handles paraphrase.
   Cons: 300 MB or more on CPU, hundreds of milliseconds per sentence, and NLI models are known
   to be weak exactly on numbers and dates, the failure that matters here. Rejected for v1.
2. **Language model as judge.** Pros: flexible, no extra model to host. Cons: a second call per
   answer, non-deterministic, and the judge shares the generator's blind spots; on free tiers
   it also halves the request budget. Rejected.
3. **Verbatim quotes.** The generator must return, for every sentence, the quotes from the
   cited sources it relied on (JSON output, enforced by the prompt and a tolerant parser).
   Verification is then deterministic: every quote must be a substring of the cited chunk
   after normalisation, and every number in the sentence must appear literally in the cited
   evidence. If the model returns no quotes, a word-overlap floor of 0.5 is the fallback. Pros:
   language-independent, zero cost, catches invented numbers, and the quotes can be shown to
   the user. Cons: a correct paraphrase without a quote is dropped.

## Decision

Option 3, implemented in `domain/citations.py`. Sentences that fail verification are dropped,
not shown; if nothing survives, the result is a refusal with reason `citations_unverified`.
The prompt passes sources as data inside `<source>` elements and says so, and two
prompt-injection cases in the eval set check that instructions inside a page are not followed.

## Consequences

Easier: no model, no network, microseconds per sentence; the unit tests enumerate the failure
modes (wrong source, invented number, quote not in source, mixed-language answer).

Harder: recall of true sentences drops when the generator paraphrases without quoting; the
prompt therefore asks for quotes first and sentences second. Numbers written as words ("vierzehn
Tage") pass the literal-number check and fall back to overlap. Both are accepted: dropping a
true sentence costs less than keeping a false one.

Revisit when a faithfulness metric on the gold quotes exists and shows the drop rate; then
compare an NLI model on the same cases, as a second gate rather than a replacement.

## Checkpoint questions

1. *Why are quotes better evidence than citation numbers?* A citation number is a claim about
   where support is; a quote is the support itself, and a substring check can confirm it
   without understanding either language.
2. *Why check numbers literally?* Because "14 Tage" versus "4 Wochen" is the whole answer for a
   user with a deadline, and no overlap ratio distinguishes them reliably.
3. *What happens when the model answers in English from a German source?* Overlap would fail
   across languages, which is the reason overlap is only the fallback. The quote is in the
   source language and the substring check passes; the sentence is kept.
