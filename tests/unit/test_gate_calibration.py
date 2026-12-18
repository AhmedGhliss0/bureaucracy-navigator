"""Threshold calibration maths (ADR-0007): the refusal threshold is read off a sweep."""

from itertools import pairwise

from hypothesis import given
from hypothesis import strategies as st

from navigator.domain.gate import (
    DEFAULT_THRESHOLDS,
    ThresholdPoint,
    recommend_threshold,
    threshold_sweep,
)

scores = st.lists(st.floats(min_value=0.0, max_value=1.0), max_size=30)


def test_sweep_reports_kept_and_refused_shares_per_threshold():
    points = threshold_sweep([0.9, 0.5, 0.2], [0.1, 0.4], thresholds=[0.3, 0.6])
    assert points[0] == ThresholdPoint(0.3, kept_answerable=2 / 3, refused_unanswerable=0.5)
    assert points[1] == ThresholdPoint(0.6, kept_answerable=1 / 3, refused_unanswerable=1.0)
    assert points[1].balanced_accuracy == (1 / 3 + 1.0) / 2


def test_empty_inputs_give_zero_shares_not_errors():
    (point,) = threshold_sweep([], [], thresholds=[0.5])
    assert point.kept_answerable == 0.0
    assert point.refused_unanswerable == 0.0


def test_default_grid_covers_the_unit_interval_in_steps_of_five_percent():
    assert DEFAULT_THRESHOLDS[0] == 0.05
    assert DEFAULT_THRESHOLDS[-1] == 0.95
    assert len(DEFAULT_THRESHOLDS) == 19


@given(answerable=scores, unanswerable=scores)
def test_raising_the_threshold_never_keeps_more_or_refuses_less(answerable, unanswerable):
    points = threshold_sweep(answerable, unanswerable)
    for earlier, later in pairwise(points):
        assert later.kept_answerable <= earlier.kept_answerable
        assert later.refused_unanswerable >= earlier.refused_unanswerable


def test_recommendation_maximises_balanced_accuracy_and_breaks_ties_strictly():
    points = [
        ThresholdPoint(0.2, kept_answerable=1.0, refused_unanswerable=0.2),
        ThresholdPoint(0.4, kept_answerable=0.9, refused_unanswerable=0.9),
        ThresholdPoint(0.6, kept_answerable=0.8, refused_unanswerable=1.0),  # same balance
        ThresholdPoint(0.8, kept_answerable=0.3, refused_unanswerable=1.0),
    ]
    best = recommend_threshold(points)
    assert best is not None
    assert best.threshold == 0.6


def test_recommendation_on_nothing_is_none():
    assert recommend_threshold([]) is None
