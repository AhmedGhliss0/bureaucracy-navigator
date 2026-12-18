"""Composition root: the only module that knows which adapter implements which port."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from navigator.adapters.clock import SystemClock
from navigator.adapters.embedders import CohereEmbedder, FastembedEmbedder, HashEmbedder
from navigator.adapters.extraction import BeautifulSoupExtractor
from navigator.adapters.fetcher import HttpxFetcher
from navigator.adapters.llm import (
    GROQ_BASE_URL,
    MISTRAL_BASE_URL,
    FakeLlm,
    OllamaLlm,
    OpenAICompatibleLlm,
)
from navigator.adapters.memory import InMemoryIndex
from navigator.adapters.postgres.store import PostgresIndex
from navigator.adapters.rerankers import (
    CohereReranker,
    CosineReranker,
    FastembedReranker,
    OverlapReranker,
)
from navigator.adapters.rules_loader import load_rules
from navigator.application.ask import AskConfig, AskPipeline
from navigator.application.crawl import Crawler
from navigator.application.index import Indexer
from navigator.application.ports import Embedder, LlmProvider, Reranker, VectorSearch
from navigator.domain.allowlist import Allowlist
from navigator.domain.checklist import Rule
from navigator.entrypoints.settings import Settings

_FAKE_EMPTY_ANSWER = '{"sentences": []}'


@dataclass(slots=True)
class Services:
    settings: Settings
    index: InMemoryIndex | PostgresIndex
    embedder: Embedder
    reranker: Reranker
    llm: LlmProvider
    pipeline: AskPipeline
    indexer: Indexer
    crawler: Crawler
    rules: list[Rule]
    allowlist: Allowlist
    page_urls: list[str]

    def close(self) -> None:
        if isinstance(self.index, PostgresIndex):
            self.index.close()


def build(settings: Settings | None = None) -> Services:
    settings = settings or Settings()
    embedder = _embedder(settings)
    index = _index(settings, embedder.dimension)
    reranker = _reranker(settings, embedder, index)
    llm = _llm(settings)
    pipeline = AskPipeline(
        lexical=index,
        vector=index,
        embedder=embedder,
        reranker=reranker,
        llm=llm,
        config=AskConfig(
            refusal_threshold=settings.refusal_threshold, final_sources=settings.final_sources
        ),
    )
    allowlist, page_urls = load_allowlist(settings.allowlist_path)
    rules = load_rules(settings.rules_path) if settings.rules_path.exists() else []
    return Services(
        settings=settings,
        index=index,
        embedder=embedder,
        reranker=reranker,
        llm=llm,
        pipeline=pipeline,
        indexer=Indexer(index, embedder),
        crawler=Crawler(HttpxFetcher(), BeautifulSoupExtractor(), allowlist, SystemClock()),
        rules=rules,
        allowlist=allowlist,
        page_urls=page_urls,
    )


def load_allowlist(path: Path) -> tuple[Allowlist, list[str]]:
    if not path.exists():
        return Allowlist(frozenset()), []
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    hosts = frozenset(str(d["host"]) for d in data.get("domains", []))
    pages = [str(p["url"]) if isinstance(p, dict) else str(p) for p in data.get("pages", [])]
    return Allowlist(hosts), pages


def _embedder(settings: Settings) -> Embedder:
    if settings.embedder == "local":
        return FastembedEmbedder(settings.local_embedding_model)
    if settings.embedder == "cohere":
        return CohereEmbedder(settings.cohere_api_key, dimension=settings.embedding_dimension)
    return HashEmbedder(settings.embedding_dimension)


def _reranker(settings: Settings, embedder: Embedder, index: VectorSearch) -> Reranker:
    if settings.reranker == "local":
        return FastembedReranker(settings.local_reranker_model)
    if settings.reranker == "cohere":
        return CohereReranker(settings.cohere_api_key)
    if settings.reranker == "overlap":
        return OverlapReranker()
    return CosineReranker(embedder, index)


def _llm(settings: Settings) -> LlmProvider:
    if settings.llm_provider == "mistral":
        return OpenAICompatibleLlm(
            base_url=MISTRAL_BASE_URL,
            api_key=settings.mistral_api_key,
            model=settings.mistral_model,
        )
    if settings.llm_provider == "groq":
        return OpenAICompatibleLlm(
            base_url=GROQ_BASE_URL, api_key=settings.groq_api_key, model=settings.groq_model
        )
    if settings.llm_provider == "ollama":
        return OllamaLlm(model=settings.ollama_model, base_url=settings.ollama_base_url)
    return FakeLlm([_FAKE_EMPTY_ANSWER])


def _index(settings: Settings, dimension: int) -> InMemoryIndex | PostgresIndex:
    if settings.store == "postgres":
        return PostgresIndex(settings.database_url, dimension=dimension)
    return InMemoryIndex()
