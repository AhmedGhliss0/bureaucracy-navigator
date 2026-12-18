from navigator.domain import gate
from navigator.domain.models import Chunk, ScoredChunk


def chunk(i: int) -> Chunk:
    return Chunk(f"c{i}", "u", ("h",), "text", i)


def test_empty_ranking_never_passes():
    decision = gate.decide([], 0.1)
    assert not decision.passed
    assert decision.top_score == 0.0


def test_threshold_is_inclusive():
    ranked = [ScoredChunk(chunk(1), 0.35, "rerank"), ScoredChunk(chunk(2), 0.1, "rerank")]
    assert gate.decide(ranked, 0.35).passed
    assert not gate.decide(ranked, 0.36).passed
