"""Citation verification (ADR-0006).

The generator is asked for numbered citations and, for every sentence, the exact spans it
relied on. Verification is then mechanical:

1. Every number in the sentence must appear literally in the cited chunks. Deadlines, fees
   and thresholds are what a user acts on, so this rule has no exceptions.
2. If the sentence carries quotes, each quote must be found in a cited chunk (whitespace and
   accents normalised). This works across languages: an English answer over German sources is
   checked by span containment, not by word overlap.
3. Without quotes, a lexical fallback applies: at least half of the sentence's content words
   must appear in the cited chunks. It is weaker and same-language only, which is why the
   prompt always asks for quotes.

An NLI model can replace step 3 later behind the same function signature.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from navigator.domain.models import Chunk, Sentence
from navigator.domain.text import content_tokens, normalise, numbers

DEFAULT_MIN_OVERLAP = 0.5


@dataclass(frozen=True, slots=True)
class VerificationReport:
    supported: tuple[Sentence, ...]
    unsupported: tuple[Sentence, ...]

    @property
    def precision(self) -> float:
        """Share of sentences whose citations actually support them."""
        total = len(self.supported) + len(self.unsupported)
        return len(self.supported) / total if total else 0.0

    @property
    def ok(self) -> bool:
        return bool(self.supported) and not self.unsupported


def verify_citations(
    sentences: Sequence[Sentence],
    sources: Mapping[int, Chunk],
    *,
    min_overlap: float = DEFAULT_MIN_OVERLAP,
) -> VerificationReport:
    """Classify each sentence as supported or unsupported by the sources it cites."""
    supported: list[Sentence] = []
    unsupported: list[Sentence] = []
    for sentence in sentences:
        if _is_supported(sentence, sources, min_overlap):
            supported.append(sentence)
        else:
            unsupported.append(sentence)
    return VerificationReport(tuple(supported), tuple(unsupported))


def _is_supported(sentence: Sentence, sources: Mapping[int, Chunk], min_overlap: float) -> bool:
    cited = [sources[n] for n in sentence.citations if n in sources]
    if not cited:
        return False
    evidence = _squash(normalise("\n".join(chunk.text for chunk in cited)))

    for number in numbers(sentence.text):
        if number not in evidence:
            return False

    if sentence.quotes:
        return all(_squash(normalise(q)) in evidence for q in sentence.quotes if q.strip())

    wanted = content_tokens(sentence.text)
    if not wanted:
        return True  # nothing checkable beyond numbers, which already passed
    overlap = len(wanted & content_tokens(evidence)) / len(wanted)
    return overlap >= min_overlap


def _squash(text: str) -> str:
    return " ".join(text.split())
