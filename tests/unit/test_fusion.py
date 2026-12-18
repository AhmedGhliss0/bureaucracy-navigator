import pytest
from hypothesis import given
from hypothesis import strategies as st

from navigator.domain.fusion import reciprocal_rank_fusion


def test_item_present_in_both_lists_beats_single_list_top():
    fused = reciprocal_rank_fusion([["a", "b", "c"], ["b", "d", "a"]])
    assert fused[0][0] in {"a", "b"}
    assert dict(fused)["b"] > dict(fused)["d"]


def test_ties_break_by_id_for_determinism():
    fused = reciprocal_rank_fusion([["x"], ["y"]])
    assert [item for item, _ in fused] == ["x", "y"]


def test_k_must_be_positive():
    with pytest.raises(ValueError, match="k must be positive"):
        reciprocal_rank_fusion([["a"]], k=0)


@given(st.lists(st.lists(st.text(min_size=1, max_size=3), unique=True, max_size=10), max_size=4))
def test_scores_are_non_increasing_and_ids_preserved(rankings: list[list[str]]):
    fused = reciprocal_rank_fusion(rankings)
    scores = [s for _, s in fused]
    assert scores == sorted(scores, reverse=True)
    assert {i for r in rankings for i in r} == {i for i, _ in fused}
