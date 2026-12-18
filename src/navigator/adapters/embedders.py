"""Embedder adapters.

- HashEmbedder: deterministic, dependency-free; for tests and for the no-model demo mode.
  It is not semantic, so vector recall with it is a lower bound, never a claim.
- FastembedEmbedder: open multilingual model on CPU via ONNX (optional extra `local`).
- CohereEmbedder: Cohere Embed Multilingual v3 over HTTP, free trial key for the live demo.
"""

from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence
from typing import Any

import httpx

from navigator.domain.text import tokens

E5_QUERY_PREFIX = "query: "
E5_PASSAGE_PREFIX = "passage: "


class HashEmbedder:
    """Bag-of-hashed-words vector, L2-normalised. Same text always gives the same vector."""

    def __init__(self, dimension: int = 384) -> None:
        if dimension <= 0:
            raise ValueError("dimension must be positive")
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._embed(t) for t in texts]

    def _embed(self, text: str) -> list[float]:
        vector = [0.0] * self._dimension
        for token in tokens(text):
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % self._dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            vector[index] += sign
        norm = math.sqrt(sum(v * v for v in vector))
        return [v / norm for v in vector] if norm else vector


DEFAULT_LOCAL_EMBEDDING_MODEL = "jinaai/jina-embeddings-v2-base-de"


class FastembedEmbedder:  # pragma: no cover - needs the optional `local` extra and a model download
    """Open embedding model on CPU through fastembed (ONNX). The default is a German-English
    bilingual model, which matches the product exactly: German sources, questions in either
    language. The dimension is probed from the model so the schema can never disagree with it.
    E5-family models expect "query:"/"passage:" prefixes; others do not."""

    def __init__(self, model_name: str = DEFAULT_LOCAL_EMBEDDING_MODEL) -> None:
        from fastembed import TextEmbedding  # noqa: PLC0415 - optional dependency, loaded on demand

        self._model = TextEmbedding(model_name=model_name)
        self._uses_e5_prefixes = "e5" in model_name.lower()
        self._dimension = len(next(iter(self._model.embed(["dimension probe"]))))

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        prefix = E5_QUERY_PREFIX if self._uses_e5_prefixes else ""
        return self._run([prefix + t for t in texts])

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        prefix = E5_PASSAGE_PREFIX if self._uses_e5_prefixes else ""
        return self._run([prefix + t for t in texts])

    def _run(self, texts: Sequence[str]) -> list[list[float]]:
        return [[float(x) for x in vec] for vec in self._model.embed(list(texts))]


class CohereEmbedder:
    """Cohere v2 embed API. Trial keys allow a small monthly volume, enough for a demo."""

    def __init__(
        self,
        api_key: str,
        *,
        model: str = "embed-multilingual-v3.0",
        dimension: int = 1024,
        base_url: str = "https://api.cohere.com",
        client: httpx.Client | None = None,
    ) -> None:
        self._client = client or httpx.Client(base_url=base_url, timeout=30.0)
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._model = model
        self._dimension = dimension

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed_queries(self, texts: Sequence[str]) -> list[list[float]]:
        return self._embed(texts, "search_query")

    def embed_passages(self, texts: Sequence[str]) -> list[list[float]]:
        return self._embed(texts, "search_document")

    def _embed(self, texts: Sequence[str], input_type: str) -> list[list[float]]:
        if not texts:
            return []
        payload: dict[str, Any] = {
            "model": self._model,
            "texts": list(texts),
            "input_type": input_type,
            "embedding_types": ["float"],
        }
        response = self._client.post("/v2/embed", json=payload, headers=self._headers)
        response.raise_for_status()
        body = response.json()
        vectors: list[list[float]] = body["embeddings"]["float"]
        return vectors
