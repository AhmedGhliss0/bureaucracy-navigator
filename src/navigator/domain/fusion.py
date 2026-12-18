"""Reciprocal rank fusion (ADR-0004).

Lexical scores (ts_rank) and cosine similarities live on incomparable scales. RRF ignores
the scores and sums 1 / (k + rank) across rankings, so no calibration is needed and a
document that is merely present in both lists outranks one that tops only one of them.
k = 60 is the value from the original paper and is not tuned here on purpose.
"""

from __future__ import annotations

from collections.abc import Sequence

DEFAULT_RRF_K = 60


def reciprocal_rank_fusion(
    rankings: Sequence[Sequence[str]], *, k: int = DEFAULT_RRF_K
) -> list[tuple[str, float]]:
    """Fuse ordered id lists into one ranking. Ties are broken by id for determinism."""
    if k <= 0:
        raise ValueError("k must be positive")
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, item_id in enumerate(ranking, start=1):
            scores[item_id] = scores.get(item_id, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda pair: (-pair[1], pair[0]))
