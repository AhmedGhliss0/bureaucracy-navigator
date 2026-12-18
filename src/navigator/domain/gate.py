"""Refusal gate (ADR-0007).

The assistant answers only when the best reranked chunk clears a threshold that is chosen
from evaluation data, not guessed. Below it, the honest output is a refusal with a pointer
to the authority that can answer.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from navigator.domain.models import ScoredChunk


@dataclass(frozen=True, slots=True)
class GateDecision:
    passed: bool
    top_score: float
    threshold: float


def decide(ranked: Sequence[ScoredChunk], threshold: float) -> GateDecision:
    """Pass when the top score reaches the threshold. An empty ranking never passes."""
    if not ranked:
        return GateDecision(passed=False, top_score=0.0, threshold=threshold)
    top = max(sc.score for sc in ranked)
    return GateDecision(passed=top >= threshold, top_score=top, threshold=threshold)


@dataclass(frozen=True, slots=True)
class ThresholdPoint:
    """How one candidate threshold behaves on the evaluation set."""

    threshold: float
    kept_answerable: float  # share of answerable cases the gate lets through
    refused_unanswerable: float  # share of unanswerable cases the gate refuses

    @property
    def balanced_accuracy(self) -> float:
        return (self.kept_answerable + self.refused_unanswerable) / 2


DEFAULT_THRESHOLDS: tuple[float, ...] = tuple(round(0.05 * i, 2) for i in range(1, 20))


def _share(flags: Sequence[bool]) -> float:
    return sum(flags) / len(flags) if flags else 0.0


def threshold_sweep(
    answerable_top_scores: Sequence[float],
    unanswerable_top_scores: Sequence[float],
    thresholds: Sequence[float] = DEFAULT_THRESHOLDS,
) -> list[ThresholdPoint]:
    """Score every candidate threshold against the top reranked score of each eval case.

    Raising the threshold can only refuse more, so `kept_answerable` is non-increasing and
    `refused_unanswerable` non-decreasing in the threshold (property-tested).
    """
    return [
        ThresholdPoint(
            threshold=t,
            kept_answerable=_share([s >= t for s in answerable_top_scores]),
            refused_unanswerable=_share([s < t for s in unanswerable_top_scores]),
        )
        for t in thresholds
    ]


def recommend_threshold(points: Sequence[ThresholdPoint]) -> ThresholdPoint | None:
    """The point with the highest balanced accuracy.

    Ties go to the stricter threshold: an unsupported answer costs the user more than a
    refusal that names the authority to ask.
    """
    if not points:
        return None
    return max(points, key=lambda p: (round(p.balanced_accuracy, 6), p.threshold))
