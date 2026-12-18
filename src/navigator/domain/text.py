"""Small, dependency-free text helpers shared by chunking, language detection and verification."""

from __future__ import annotations

import re
import unicodedata

_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)
_NUMBER_RE = re.compile(r"\d+(?:[.,]\d+)*")
_SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?])\s+(?=[A-ZÄÖÜ0-9„\"(])")

MIN_CONTENT_TOKEN_LENGTH = 4


def normalise(text: str) -> str:
    """Lowercase and strip accents so that "Gebühr" and "gebuehr"-style variants compare equal
    enough for overlap heuristics. Not for display."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def tokens(text: str) -> list[str]:
    """Word tokens, lowercased, accents stripped."""
    return _WORD_RE.findall(normalise(text))


def content_tokens(text: str) -> set[str]:
    """Tokens that carry meaning for support checks: longer words and all numbers."""
    return {t for t in tokens(text) if len(t) >= MIN_CONTENT_TOKEN_LENGTH or t.isdigit()}


def numbers(text: str) -> set[str]:
    """Numbers as written, including decimal and thousands separators.

    Deadlines, fees and thresholds are the facts users act on, so a sentence that states a
    number must be backed by a source containing that same number.
    """
    return set(_NUMBER_RE.findall(text))


def split_sentences(text: str) -> list[str]:
    """Conservative sentence split: only after .!? followed by whitespace and an uppercase,
    digit or quote. Abbreviations like "z.B." mostly survive because the next char is lowercase."""
    parts = _SENTENCE_SPLIT_RE.split(text.strip())
    return [p.strip() for p in parts if p.strip()]


def word_count(text: str) -> int:
    """Number of word tokens; the unit the chunker budgets with."""
    return len(_WORD_RE.findall(text))
