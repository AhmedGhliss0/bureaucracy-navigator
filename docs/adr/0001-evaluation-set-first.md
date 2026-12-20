# ADR 0001: Write the evaluation set before the retrieval code

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

A retrieval-augmented system is easy to make *feel* good: ask it five questions you already know
the answer to, read five plausible answers, ship. It is hard to make it *measurably* good, and
impossible to keep it good while changing the chunker, the embedding model or the fusion
without a fixed set of questions with known answers.

The questions this project must answer are the ones I asked myself while relocating to Berlin:
how long after moving in must I register, when may I apply for the Blue Card from a national
visa, what does the Fiktionsbescheinigung do, who insures me. The official pages exist; the
difficulty is finding the right paragraph and not inventing a deadline.

Constraints: zero cost, a corpus of a few official pages (8 today), German and English in the
same index, and a portfolio reader who wants numbers, not adjectives.

## Options considered

1. **Hand-written evaluation set first, with URL-level gold sources and verbatim gold quotes;
   categories for answerable, German-term, multi-hop, prompt-injection and unanswerable
   questions.** Pros: every later change is comparable; unanswerable cases make refusal
   measurable; the quotes are ground truth for a later faithfulness check. Cons: slow to write
   (an afternoon for 53 cases); small, so single cases move the numbers by about two points.
2. **Build first, test by hand.** Pros: fastest start. Cons: no regression detection; the
   refusal threshold would be guessed; stage-by-stage comparison impossible. Rejected.
3. **Generate the set with a language model from the crawled pages.** Pros: hundreds of cases in
   minutes. Cons: generated questions mirror the wording of the chunk they came from and inflate
   lexical recall; they never contain the questions real people ask in the wrong words.
   Rejected as the primary set; acceptable later as a clearly labelled augmentation.

## Decision

Option 1. `evals/cases.yaml` holds 53 cases (46 with a gold URL, 7 unanswerable). The harness
reports, per retrieval stage, recall@5 and MRR over answerable cases, and refusal accuracy over
unanswerable ones. Gold is at URL level, not chunk level, because chunk ids change with every
chunker change while URLs are stable; the price is that a hit on the wrong paragraph of the
right page counts as a hit, which the gold quotes will tighten later.

Every retrieval or model change adds a row to `docs/experiments.md`. No row, no merge.

## Consequences

Easier: choosing between models and parameters is a table lookup; the refusal threshold is read
off a sweep (ADR-0007); regressions show up as a changed number in a pull request.

Harder: 46 answerable cases means a difference below 0.05 in recall is one or two cases and not
a conclusion. The set grows with every bug, so numbers across rows are only comparable when the
case count is the same. Writing a case for every bug is a discipline, not a tool.

Revisit when the corpus passes about 50 pages or the set passes 200 cases: then stratified
sampling and chunk-level gold become worth their cost.

## Checkpoint questions

1. *Why do unanswerable cases matter?* Without them, "refusal accuracy" cannot exist and the
   system is rewarded for always answering. Seven cases out of 53 is enough to see whether a
   threshold is roughly right, not enough to tune it finely, which is why the sweep in
   ADR-0007 reports both shares instead of a single number.
2. *Why is gold at URL level a weakness?* A long page with several sections can produce a hit
   from the wrong section. The verbatim `gold_quotes` are the fix: a future faithfulness metric
   checks that the cited chunk contains the quote.
3. *Why not more cases from a model?* They would be answered well for the wrong reason: the
   question and the chunk share vocabulary by construction, so lexical search looks better than
   it is on real questions. If added, they get their own category and are reported separately.
