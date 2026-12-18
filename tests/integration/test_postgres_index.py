"""Real Postgres with pgvector via Testcontainers. Skipped automatically without Docker."""

import pytest

from navigator.adapters.embedders import HashEmbedder
from navigator.adapters.postgres.store import PostgresIndex
from navigator.application.index import Indexer
from navigator.domain.models import Document, Language
from tests.conftest import ANMELDUNG_URL, BLUE_CARD_URL

pytestmark = pytest.mark.integration

testcontainers = pytest.importorskip("testcontainers.postgres")


@pytest.fixture(scope="module")
def pg_index():
    try:
        container = testcontainers.PostgresContainer("pgvector/pgvector:pg16", driver=None)
        container.start()
    except Exception as exc:  # noqa: BLE001 - any Docker problem means "skip", not "fail"
        pytest.skip(f"Docker not available: {exc}")
    index = PostgresIndex(container.get_connection_url(), dimension=64)
    index.initialise_schema()
    yield index
    index.close()
    container.stop()


def test_upsert_search_and_idempotent_reindex(pg_index: PostgresIndex, corpus: list[Document]):
    indexer = Indexer(pg_index, HashEmbedder(64))
    first = indexer.index_many(corpus)
    assert first == pg_index.count_chunks() > 0
    assert indexer.index_many(corpus) == 0  # unchanged hashes are skipped
    assert sorted(pg_index.list_urls()) == sorted(d.url for d in corpus)

    de = pg_index.search_lexical("Anmeldung Einzug Tage", Language.DE, limit=5)
    assert de
    assert de[0].chunk.document_url == ANMELDUNG_URL

    en = pg_index.search_lexical("health insurer employer 14 days", Language.EN, limit=5)
    assert en
    assert en[0].chunk.document_url.endswith("health-insurance")

    query = HashEmbedder(64).embed_queries(["Gebühr Blaue Karte elektronischer Aufenthaltstitel"])[
        0
    ]
    vec = pg_index.search_vector(query, limit=3)
    assert vec
    assert vec[0].chunk.document_url == BLUE_CARD_URL
    assert all(-1.0 <= sc.score <= 1.0 for sc in vec)


def test_reindex_with_force_replaces_chunks(pg_index: PostgresIndex, corpus: list[Document]):
    before = pg_index.count_chunks()
    assert Indexer(pg_index, HashEmbedder(64)).index(corpus[0], force=True) > 0
    assert pg_index.count_chunks() == before
