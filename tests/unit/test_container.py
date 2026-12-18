"""The composition root wires adapters from settings; no network is touched here."""

from pathlib import Path

from navigator.adapters.embedders import CohereEmbedder, HashEmbedder
from navigator.adapters.llm import FakeLlm, OllamaLlm, OpenAICompatibleLlm
from navigator.adapters.memory import InMemoryIndex
from navigator.adapters.rerankers import CohereReranker, OverlapReranker
from navigator.domain.models import Refusal
from navigator.entrypoints.container import build, load_allowlist
from navigator.entrypoints.settings import Settings


def test_default_settings_build_a_memory_stack_that_refuses_politely():
    svc = build(Settings(store="memory", embedder="hash", reranker="overlap", llm_provider="fake"))
    assert isinstance(svc.index, InMemoryIndex)
    assert isinstance(svc.embedder, HashEmbedder)
    assert isinstance(svc.reranker, OverlapReranker)
    assert isinstance(svc.llm, FakeLlm)
    assert svc.rules, "repository rules are loaded by default"
    assert svc.page_urls, "repository allow-list pages are loaded by default"
    result = svc.pipeline.ask("How many days do I have to register my address?")
    assert isinstance(result, Refusal)  # empty index: nothing to cite, so it refuses
    svc.close()


def test_provider_selection_without_network():
    cohere = build(Settings(embedder="cohere", reranker="cohere", cohere_api_key="x"))
    assert isinstance(cohere.embedder, CohereEmbedder)
    assert isinstance(cohere.reranker, CohereReranker)
    assert cohere.embedder.dimension == 384  # follows settings, not the model default

    mistral = build(Settings(llm_provider="mistral", mistral_api_key="x"))
    assert isinstance(mistral.llm, OpenAICompatibleLlm)
    groq = build(Settings(llm_provider="groq", groq_api_key="x"))
    assert isinstance(groq.llm, OpenAICompatibleLlm)
    ollama = build(Settings(llm_provider="ollama"))
    assert isinstance(ollama.llm, OllamaLlm)


def test_allowlist_loader_handles_missing_file_and_page_shapes(tmp_path: Path):
    allowlist, pages = load_allowlist(tmp_path / "missing.yaml")
    assert not allowlist.hosts
    assert pages == []
    path = tmp_path / "allow.yaml"
    path.write_text(
        "domains:\n  - host: a.test\npages:\n  - url: https://a.test/x\n  - https://a.test/y\n",
        encoding="utf-8",
    )
    allowlist, pages = load_allowlist(path)
    assert allowlist.allows("https://a.test/anything")
    assert pages == ["https://a.test/x", "https://a.test/y"]
