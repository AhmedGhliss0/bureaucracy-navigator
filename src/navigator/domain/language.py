"""Question language detection without a model.

Why a stopword heuristic and not a library: questions are short, the only two candidates are
German and English, and a dependency-free rule is testable and explainable. The result only
chooses the answer language and the full-text-search configuration; a wrong guess degrades,
it does not break.
"""

from __future__ import annotations

from navigator.domain.models import Language
from navigator.domain.text import tokens

_GERMAN = frozenset(
    {
        "ich",
        "muss",
        "wie",
        "wo",
        "wann",
        "was",
        "welche",
        "welcher",
        "und",
        "oder",
        "nicht",
        "der",
        "die",
        "das",
        "ein",
        "eine",
        "einen",
        "für",
        "fur",
        "mit",
        "nach",
        "bei",
        "kann",
        "brauche",
        "gibt",
        "ist",
        "sind",
        "wird",
        "meine",
        "mein",
        "anmeldung",
        "wohnung",
        "krankenkasse",
        "termin",
        "frist",
        "tage",
        "wochen",
        "antrag",
        "aufenthaltstitel",
        "blaue",
        "karte",
    }
)
_ENGLISH = frozenset(
    {
        "i",
        "do",
        "does",
        "how",
        "where",
        "when",
        "what",
        "which",
        "and",
        "or",
        "not",
        "the",
        "a",
        "an",
        "for",
        "with",
        "after",
        "at",
        "can",
        "need",
        "is",
        "are",
        "will",
        "my",
        "register",
        "registration",
        "apartment",
        "insurance",
        "appointment",
        "deadline",
        "days",
        "weeks",
        "apply",
        "permit",
        "blue",
        "card",
        "many",
        "long",
    }
)


def detect_language(text: str, *, default: Language = Language.EN) -> Language:
    """Return DE or EN by stopword votes. Ties and empty input fall back to `default`."""
    toks = tokens(text)
    german = sum(1 for t in toks if t in _GERMAN)
    english = sum(1 for t in toks if t in _ENGLISH)
    if german > english:
        return Language.DE
    if english > german:
        return Language.EN
    return default
