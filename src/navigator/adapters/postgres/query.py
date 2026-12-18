"""Query construction for Postgres full-text search.

`websearch_to_tsquery` ANDs the words of a query by default. For a natural-language question
("Innerhalb welcher Frist muss ich meine neue Wohnung in Berlin anmelden?") that demands every
word in one chunk and recall collapses. Joining the meaningful words with OR turns the query
into a ranked union: `ts_rank_cd` then rewards chunks that match more of the words, and the
text-search configuration still removes stopwords and stems what remains.
"""

from __future__ import annotations

import re

_WORD_RE = re.compile(r"\w+", re.UNICODE)
MIN_WORD_CHARS = 3


def or_query(question: str) -> str:
    """Return the question rewritten in websearch syntax with OR between distinct words.

    Accents and umlauts are kept: the German text-search dictionary expects them. Words
    shorter than three characters are dropped unless they are numbers, which carry meaning
    (fees, years, deadlines).
    """
    words: list[str] = []
    for word in _WORD_RE.findall(question.lower()):
        if (len(word) >= MIN_WORD_CHARS or word.isdigit()) and word not in words:
            words.append(word)
    return " OR ".join(words) if words else question
