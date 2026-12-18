"""Adapters that talk HTTP are tested against httpx.MockTransport: no network, exact payloads."""

import json
from collections.abc import Callable

import httpx

from navigator.adapters.embedders import CohereEmbedder, HashEmbedder
from navigator.adapters.llm import GenerationOptions, OllamaLlm, OpenAICompatibleLlm
from navigator.adapters.rerankers import CohereReranker, OverlapReranker
from navigator.domain.models import Chunk


def _client(handler: Callable[[httpx.Request], httpx.Response]) -> httpx.Client:
    return httpx.Client(base_url="https://api.test", transport=httpx.MockTransport(handler))


def test_hash_embedder_is_deterministic_and_normalised():
    e = HashEmbedder(32)
    a = e.embed_queries(["Anmeldung Wohnung"])[0]
    b = e.embed_passages(["Anmeldung Wohnung"])[0]
    assert a == b
    assert len(a) == 32
    assert abs(sum(x * x for x in a) - 1.0) < 1e-9


def test_cohere_embedder_sends_input_type_and_reads_floats():
    seen: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["path"] = request.url.path
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"embeddings": {"float": [[0.1, 0.2]]}})

    e = CohereEmbedder("key", dimension=2, client=_client(handler))
    assert e.embed_passages(["hello"]) == [[0.1, 0.2]]
    assert seen["path"] == "/v2/embed"
    assert seen["body"]["input_type"] == "search_document"  # type: ignore[index]
    assert e.embed_queries([]) == []


def test_cohere_reranker_maps_indices_back_to_chunks():
    chunks = [Chunk(f"c{i}", "u", ("h",), f"text {i}", i) for i in range(3)]

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["top_n"] == 2
        assert len(body["documents"]) == 3
        return httpx.Response(
            200,
            json={
                "results": [
                    {"index": 2, "relevance_score": 0.9},
                    {"index": 0, "relevance_score": 0.4},
                ]
            },
        )

    ranked = CohereReranker("key", client=_client(handler)).rerank("q", chunks, top_k=2)
    assert [sc.chunk.chunk_id for sc in ranked] == ["c2", "c0"]
    assert ranked[0].score == 0.9


def test_overlap_reranker_scores_in_unit_interval():
    chunks = [
        Chunk("a", "u", ("Fristen",), "innerhalb von 14 Tagen anmelden", 0),
        Chunk("b", "u", ("x",), "unrelated words here", 1),
    ]
    ranked = OverlapReranker().rerank("Tagen anmelden", chunks, top_k=2)
    assert ranked[0].chunk.chunk_id == "a"
    assert 0.0 <= ranked[1].score <= ranked[0].score <= 1.0


def test_openai_compatible_llm_retries_once_on_429():
    calls = {"n": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, json={"error": "slow down"})
        body = json.loads(request.content)
        assert body["response_format"] == {"type": "json_object"}
        return httpx.Response(
            200, json={"choices": [{"message": {"content": '{"sentences": []}'}}]}
        )

    llm = OpenAICompatibleLlm(
        base_url="https://api.test",
        api_key="k",
        model="m",
        client=_client(handler),
        options=GenerationOptions(retry_pause_seconds=0.0),
    )
    assert llm.complete(system="s", user="u") == '{"sentences": []}'
    assert calls["n"] == 2


def test_ollama_llm_reads_message_content():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/chat"
        return httpx.Response(200, json={"message": {"content": "{}"}})

    assert OllamaLlm(model="m", client=_client(handler)).complete(system="s", user="u") == "{}"
