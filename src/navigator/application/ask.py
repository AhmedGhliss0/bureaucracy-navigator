"""The ask pipeline: detect -> retrieve (lexical + vector) -> fuse -> rerank -> gate ->
generate -> verify. Each stage is a small step that can short-circuit into a refusal.

Pattern: pipeline of stages (a light Chain of Responsibility). Stages are plain methods, not
classes, because there are six of them and they share one config; classes would be ceremony.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from navigator.application.answer_parsing import parse_llm_answer
from navigator.application.ports import Embedder, LexicalSearch, LlmProvider, Reranker, VectorSearch
from navigator.application.prompts import SYSTEM_PROMPT, build_user_prompt
from navigator.domain import gate
from navigator.domain.citations import verify_citations
from navigator.domain.fusion import reciprocal_rank_fusion
from navigator.domain.language import detect_language
from navigator.domain.models import Answer, AskResult, Chunk, Language, Refusal, ScoredChunk

DEFAULT_WHERE_TO_ASK: Mapping[Language, tuple[str, ...]] = {
    Language.DE: (
        "Bürgeramt Ihres Bezirks (service.berlin.de)",
        "Landesamt für Einwanderung Berlin (berlin.de/einwanderung)",
        "Ihre Krankenkasse",
    ),
    Language.EN: (
        "Your district's Bürgeramt (service.berlin.de)",
        "Berlin State Office for Immigration (berlin.de/einwanderung)",
        "Your health insurer",
    ),
}


@dataclass(frozen=True, slots=True)
class AskConfig:
    candidates_per_retriever: int = 30
    fused_candidates: int = 30
    final_sources: int = 5
    refusal_threshold: float = 0.35
    rrf_k: int = 60


@dataclass(frozen=True, slots=True)
class RetrievalTrace:
    """Everything the evaluator needs to score each stage separately."""

    lexical: tuple[ScoredChunk, ...]
    vector: tuple[ScoredChunk, ...]
    fused: tuple[ScoredChunk, ...]
    reranked: tuple[ScoredChunk, ...]


@dataclass(slots=True)
class AskPipeline:
    lexical: LexicalSearch
    vector: VectorSearch
    embedder: Embedder
    reranker: Reranker
    llm: LlmProvider
    config: AskConfig = field(default_factory=AskConfig)
    where_to_ask: Mapping[Language, tuple[str, ...]] = field(
        default_factory=lambda: dict(DEFAULT_WHERE_TO_ASK)
    )

    def retrieve(self, question: str, language: Language) -> RetrievalTrace:
        """Run retrieval and ranking without generation. Shared by ask() and the evaluator."""
        n = self.config.candidates_per_retriever
        lexical = self.lexical.search_lexical(question, language, limit=n)
        query_vector = self.embedder.embed_queries([question])[0]
        vector = self.vector.search_vector(query_vector, limit=n)

        by_id: dict[str, Chunk] = {sc.chunk.chunk_id: sc.chunk for sc in (*lexical, *vector)}
        fused_ids = reciprocal_rank_fusion(
            [[sc.chunk.chunk_id for sc in lexical], [sc.chunk.chunk_id for sc in vector]],
            k=self.config.rrf_k,
        )[: self.config.fused_candidates]
        fused = tuple(ScoredChunk(by_id[cid], score, "fusion") for cid, score in fused_ids)

        reranked = tuple(
            self.reranker.rerank(
                question, [sc.chunk for sc in fused], top_k=self.config.final_sources
            )
        )
        return RetrievalTrace(tuple(lexical), tuple(vector), fused, reranked)

    def ask(self, question: str) -> AskResult:
        language = detect_language(question)
        trace = self.retrieve(question, language)

        decision = gate.decide(trace.reranked, self.config.refusal_threshold)
        if not decision.passed:
            return self._refuse(question, language, "no_sufficient_source", decision.top_score)

        sources = tuple(sc.chunk for sc in trace.reranked)
        raw = self.llm.complete(
            system=SYSTEM_PROMPT, user=build_user_prompt(question, language, sources)
        )
        sentences = parse_llm_answer(raw)
        if not sentences:
            return self._refuse(question, language, "model_found_no_answer", decision.top_score)

        report = verify_citations(sentences, dict(enumerate(sources, start=1)))
        if not report.supported:
            return self._refuse(question, language, "citations_unverified", decision.top_score)
        # Unsupported sentences are dropped rather than shown: a partially grounded answer is
        # still grounded, a sentence without support is a guess.
        return Answer(question, language, report.supported, sources)

    def _refuse(self, question: str, language: Language, reason: str, top: float) -> Refusal:
        return Refusal(
            question=question,
            language=language,
            reason=reason,
            where_to_ask=self.where_to_ask.get(language, ()),
            top_score=top,
        )


def sources_summary(result: AskResult) -> Sequence[str]:
    """Human-readable list of cited URLs, deduplicated in citation order."""
    if isinstance(result, Refusal):
        return ()
    seen: list[str] = []
    for chunk in result.sources:
        if chunk.document_url not in seen:
            seen.append(chunk.document_url)
    return seen
