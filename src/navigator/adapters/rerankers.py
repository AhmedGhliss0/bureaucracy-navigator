"""Reranker adapters. All return scores in [0, 1] so one refusal threshold applies to all.

- OverlapReranker: deterministic lexical overlap; the test double.
- CosineReranker: re-scores candidates with the stored embeddings; the CPU-friendly default
  (docs/experiments.md shows why: the vector stage is the strongest and the cross-encoder
  costs over a minute per question on a laptop CPU).
- FastembedReranker: BAAI/bge-reranker-v2-m3 cross-encoder on CPU (optional extra `local`);
  the quality ceiling, used offline.
- CohereReranker: Cohere Rerank 3.5 over HTTP, free trial key.
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import httpx

from navigator.application.ports import Embedder, VectorSearch
from navigator.domain.models import Chunk, ScoredChunk
from navigator.domain.text import content_tokens


class OverlapReranker:
    """Score = share of the query's content tokens found in the chunk (heading included)."""

    def rerank(self, query: str, chunks: Sequence[Chunk], *, top_k: int) -> list[ScoredChunk]:
        wanted = content_tokens(query)
        scored: list[ScoredChunk] = []
        for chunk in chunks:
            have = content_tokens(chunk.embedding_text)
            score = len(wanted & have) / len(wanted) if wanted else 0.0
            scored.append(ScoredChunk(chunk, score, "rerank"))
        scored.sort(key=lambda sc: (-sc.score, sc.chunk.chunk_id))
        return scored[:top_k]


class CosineReranker:
    """Order the fused candidates by cosine similarity between the query embedding and each
    chunk's stored embedding. One query embedding and one SQL lookup; no second model.

    Negative similarities are clamped to 0 so every reranker reports scores in [0, 1] and the
    refusal threshold keeps one meaning (ADR-0005, ADR-0007).
    """

    def __init__(self, embedder: Embedder, vectors: VectorSearch) -> None:
        self._embedder = embedder
        self._vectors = vectors

    def rerank(self, query: str, chunks: Sequence[Chunk], *, top_k: int) -> list[ScoredChunk]:
        if not chunks:
            return []
        query_vector = self._embedder.embed_queries([query])[0]
        similarity = self._vectors.similarities(query_vector, [c.chunk_id for c in chunks])
        scored = [
            ScoredChunk(chunk, max(0.0, similarity.get(chunk.chunk_id, 0.0)), "rerank")
            for chunk in chunks
        ]
        scored.sort(key=lambda sc: (-sc.score, sc.chunk.chunk_id))
        return scored[:top_k]


DEFAULT_LOCAL_RERANKER_MODEL = "BAAI/bge-reranker-v2-m3-int8"


class FastembedReranker:  # pragma: no cover - needs the optional `local` extra and a model download
    """Multilingual cross-encoder on CPU. The int8 build is a quarter of the size of the
    full model with the same ranking behaviour at this scale."""

    def __init__(self, model_name: str = DEFAULT_LOCAL_RERANKER_MODEL) -> None:
        from fastembed.rerank.cross_encoder import TextCrossEncoder  # noqa: PLC0415

        self._model = TextCrossEncoder(model_name=model_name)

    def rerank(self, query: str, chunks: Sequence[Chunk], *, top_k: int) -> list[ScoredChunk]:
        if not chunks:
            return []
        raw_scores = list(self._model.rerank(query, [c.embedding_text for c in chunks]))
        scored = [
            ScoredChunk(chunk, _sigmoid(float(score)), "rerank")
            for chunk, score in zip(chunks, raw_scores, strict=True)
        ]
        scored.sort(key=lambda sc: (-sc.score, sc.chunk.chunk_id))
        return scored[:top_k]


class CohereReranker:
    def __init__(
        self,
        api_key: str,
        *,
        model: str = "rerank-v3.5",
        base_url: str = "https://api.cohere.com",
        client: httpx.Client | None = None,
    ) -> None:
        self._client = client or httpx.Client(base_url=base_url, timeout=30.0)
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._model = model

    def rerank(self, query: str, chunks: Sequence[Chunk], *, top_k: int) -> list[ScoredChunk]:
        if not chunks:
            return []
        payload: dict[str, Any] = {
            "model": self._model,
            "query": query,
            "documents": [c.embedding_text for c in chunks],
            "top_n": top_k,
        }
        response = self._client.post("/v2/rerank", json=payload, headers=self._headers)
        response.raise_for_status()
        results: list[dict[str, Any]] = response.json()["results"]
        return [
            ScoredChunk(chunks[int(r["index"])], float(r["relevance_score"]), "rerank")
            for r in results
        ]


def _sigmoid(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))
