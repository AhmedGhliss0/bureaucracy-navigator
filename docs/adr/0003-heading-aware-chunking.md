# ADR 0003: Heading-aware chunking with a parent path

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

A chunk is the unit that is embedded, searched, reranked and cited. Too large and the embedding
averages away the one sentence that matters, the cross-encoder truncates, and the citation
points at a wall of text. Too small and "within 14 days" loses the heading that says *of what*.
Official pages are organised by headings ("Voraussetzungen", "Gebühren", "Fristen") and the
heading is often the only place the topic is named.

## Options considered

1. **Fixed windows of N tokens with overlap.** Pros: simple, corpus-agnostic, the default in
   most tutorials. Cons: splits sections mid-sentence, loses the heading, and overlapping text
   appears twice in citations. Rejected.
2. **Heading-aware sections.** Each extracted section becomes a chunk; sections above a maximum
   are split at sentence boundaries; sections below a minimum are merged backwards into their
   predecessor; the text that is embedded is the heading path joined to the section text. Pros:
   every chunk knows what it is about; citations read "Blaue Karte EU > Gebühren". Cons: chunk
   sizes vary; parameters to choose.
3. **One chunk per page.** Pros: no chunking bugs. Cons: a page like the Blue Card page has a
   dozen topics; the citation would not say which paragraph; cross-encoders truncate at about
   512 tokens. Rejected.

## Decision

Option 2 with `max_words=300`, `min_words=40`. Chunk ids are `<content-hash-prefix>:<position>`
so a changed page produces new ids and stale chunks are replaced on upsert. The embedding text
is `" > ".join(heading_path) + "\n" + text`, so the vector carries the topic even when the
paragraph itself only says "The fee is 100 euros".

## Consequences

Easier: citations are specific; the cross-encoder sees complete thoughts; a section that
changes on the source changes exactly one chunk.

Harder: the parameters were chosen by reading the corpus (8 pages gave 51 chunks, median
around 120 words), not by a sweep; a chunk-size experiment belongs in `docs/experiments.md`
once the faithfulness metric exists, because recall@URL cannot see chunk quality.

Revisit when pages with tables of numbers appear (tables are flattened to cells today) or when
the faithfulness metric shows cited chunks missing the quoted sentence.

## Checkpoint questions

1. *Why merge small sections backwards and not forwards?* A short section ("Gebühren: keine")
   belongs to the heading before it, which is what the reader just saw. Merging forwards would
   attach it to the next topic.
2. *Why put the heading path into the embedded text and not only into metadata?* Because the
   vector is computed from text only. "100 Euro" without its heading embeds near every other
   fee on every other page; with "Blaue Karte EU > Gebühren" it embeds near Blue Card questions.
3. *What does `max_words` protect?* The reranker's input length and the embedding's focus. 300
   words is roughly 400–450 tokens, under the 512-token budget of the cross-encoder together
   with the question.
