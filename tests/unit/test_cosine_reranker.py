"""CosineReranker: the CPU-friendly default that reuses the embeddings already in the store."""

from navigator.adapters.embedders import HashEmbedder
from navigator.adapters.memory import InMemoryIndex
from navigator.adapters.rerankers import CosineReranker
from navigator.entrypoints.container import build
from navigator.entrypoints.settings import Settings
from tests.conftest import ANMELDUNG_URL


def test_in_memory_similarities_cover_known_ids_only(index: InMemoryIndex):
    ids = list(index.entries)[:3]
    query = HashEmbedder(64).embed_queries(["Anmeldung Frist"])[0]
    result = index.similarities(query, [*ids, "missing:0000"])
    assert set(result) == set(ids)
    assert all(-1.0 <= v <= 1.0 for v in result.values())


def test_cosine_reranker_reproduces_the_vector_order_over_its_candidates(index: InMemoryIndex):
    """The contract: candidates come back in the order the vector search would give them,
    whatever list (lexical, vector, fused) they arrived in."""
    embedder = HashEmbedder(64)
    question = "Anmeldung innerhalb von 14 Tagen nach dem Einzug bei der Meldebehörde"
    chunks = [e.chunk for e in index.entries.values()]
    ranked = CosineReranker(embedder, index).rerank(question, chunks, top_k=3)

    expected = index.search_vector(embedder.embed_queries([question])[0], limit=3)
    assert [sc.chunk.chunk_id for sc in ranked] == [sc.chunk.chunk_id for sc in expected]
    assert ranked[0].chunk.document_url == ANMELDUNG_URL
    assert [sc.score for sc in ranked] == [max(0.0, sc.score) for sc in expected]
    assert all(0.0 <= sc.score <= 1.0 for sc in ranked)
    assert all(sc.source == "rerank" for sc in ranked)


def test_cosine_reranker_on_nothing_is_empty(index: InMemoryIndex):
    assert CosineReranker(HashEmbedder(64), index).rerank("anything", [], top_k=5) == []


def test_container_wires_cosine_as_the_default_reranker():
    services = build(Settings(store="memory", embedder="hash"))
    assert isinstance(services.reranker, CosineReranker)
