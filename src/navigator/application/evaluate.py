"""Retrieval evaluation (ADR-0001): the eval set is the specification.

For every case with a gold URL we check whether a chunk from that URL appears in the top k
of each stage: lexical only, vector only, fused, reranked. Recall@k and MRR per stage show
exactly which stage earns its place. Unanswerable cases are checked against the gate, and
the top reranked score of every case feeds the threshold sweep that picks the refusal
threshold from data (ADR-0007).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from navigator.application.ask import AskPipeline
from navigator.domain import gate
from navigator.domain.gate import ThresholdPoint
from navigator.domain.language import detect_language
from navigator.domain.models import ScoredChunk


@dataclass(frozen=True, slots=True)
class EvalCase:
    case_id: str
    category: str  # answerable | unanswerable | multi-hop | german-term | injection
    question: str
    gold_url: str | None
    expected: str


@dataclass(slots=True)
class StageMetrics:
    hits: int = 0
    reciprocal_ranks: list[float] = field(default_factory=list)

    def record(self, ranked: Sequence[ScoredChunk], gold_url: str, k: int) -> None:
        rank = next(
            (i for i, sc in enumerate(ranked[:k], start=1) if sc.chunk.document_url == gold_url),
            None,
        )
        if rank is not None:
            self.hits += 1
            self.reciprocal_ranks.append(1.0 / rank)
        else:
            self.reciprocal_ranks.append(0.0)

    def recall(self) -> float:
        n = len(self.reciprocal_ranks)
        return self.hits / n if n else 0.0

    def mrr(self) -> float:
        n = len(self.reciprocal_ranks)
        return sum(self.reciprocal_ranks) / n if n else 0.0


@dataclass(slots=True)
class EvalReport:
    k: int
    answerable_cases: int = 0
    unanswerable_cases: int = 0
    refused_correctly: int = 0
    stages: dict[str, StageMetrics] = field(
        default_factory=lambda: {
            "lexical": StageMetrics(),
            "vector": StageMetrics(),
            "fused": StageMetrics(),
            "reranked": StageMetrics(),
        }
    )
    misses: list[tuple[str, str]] = field(default_factory=list)  # (case_id, stage)
    answerable_top_scores: list[float] = field(default_factory=list)
    unanswerable_top_scores: list[float] = field(default_factory=list)

    def refusal_accuracy(self) -> float:
        return self.refused_correctly / self.unanswerable_cases if self.unanswerable_cases else 0.0

    def as_markdown_row(self, label: str) -> str:
        cells = [label, str(self.answerable_cases)]
        for stage in ("lexical", "vector", "fused", "reranked"):
            m = self.stages[stage]
            cells.append(f"{m.recall():.2f} / {m.mrr():.2f}")
        cells.append(f"{self.refusal_accuracy():.2f}")
        return "| " + " | ".join(cells) + " |"

    def sweep(self, thresholds: Sequence[float] = gate.DEFAULT_THRESHOLDS) -> list[ThresholdPoint]:
        return gate.threshold_sweep(
            self.answerable_top_scores, self.unanswerable_top_scores, thresholds
        )

    def as_markdown_sweep(self, thresholds: Sequence[float] = gate.DEFAULT_THRESHOLDS) -> str:
        lines = [
            "| threshold | answerable kept | unanswerable refused | balanced |",
            "|---|---|---|---|",
        ]
        lines.extend(
            f"| {p.threshold:.2f} | {p.kept_answerable:.2f} | {p.refused_unanswerable:.2f} "
            f"| {p.balanced_accuracy:.2f} |"
            for p in self.sweep(thresholds)
        )
        return "\n".join(lines)


def evaluate_retrieval(
    pipeline: AskPipeline, cases: Sequence[EvalCase], *, k: int = 5
) -> EvalReport:
    report = EvalReport(k=k)
    for case in cases:
        language = detect_language(case.question)
        trace = pipeline.retrieve(case.question, language)
        decision = gate.decide(trace.reranked, pipeline.config.refusal_threshold)
        if case.gold_url is None:
            report.unanswerable_cases += 1
            report.unanswerable_top_scores.append(decision.top_score)
            if not decision.passed:
                report.refused_correctly += 1
            continue
        report.answerable_cases += 1
        report.answerable_top_scores.append(decision.top_score)
        for stage, ranked in (
            ("lexical", trace.lexical),
            ("vector", trace.vector),
            ("fused", trace.fused),
            ("reranked", trace.reranked),
        ):
            before = report.stages[stage].hits
            report.stages[stage].record(ranked, case.gold_url, k)
            if report.stages[stage].hits == before:
                report.misses.append((case.case_id, stage))
    return report
