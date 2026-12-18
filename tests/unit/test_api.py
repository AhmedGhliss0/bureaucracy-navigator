from fastapi.testclient import TestClient

from navigator.adapters.clock import SystemClock
from navigator.adapters.extraction import BeautifulSoupExtractor
from navigator.adapters.memory import InMemoryIndex
from navigator.application.crawl import Crawler
from navigator.application.index import Indexer
from navigator.domain.allowlist import Allowlist
from navigator.domain.checklist import Condition, Deadline, Operator, Rule, StepTemplate
from navigator.domain.models import Language
from navigator.entrypoints.api import create_app
from navigator.entrypoints.container import Services
from navigator.entrypoints.settings import Settings
from tests.conftest import make_pipeline
from tests.unit.test_crawl import FakeFetcher

GOOD = (
    '{"sentences": [{"text": "You must register with the registration office within 14 days '
    'of moving in.", "citations": [1], '
    '"quotes": ["innerhalb von 14 Tagen nach dem Einzug bei der Meldebehörde anmelden"]}]}'
)


def make_services(index: InMemoryIndex) -> Services:
    pipeline = make_pipeline(index, [GOOD])
    rules = [
        Rule(
            "anmeldung",
            when_all=(Condition("moves_to_germany", Operator.EQ, True),),
            steps=(
                StepTemplate(
                    "register-address",
                    {Language.EN: "Register your address"},
                    "https://x",
                    Deadline("move_in_date", 14),
                ),
            ),
        )
    ]
    return Services(
        settings=Settings(store="memory"),
        index=index,
        embedder=pipeline.embedder,
        reranker=pipeline.reranker,
        llm=pipeline.llm,
        pipeline=pipeline,
        indexer=Indexer(index, pipeline.embedder),
        crawler=Crawler(
            FakeFetcher({}), BeautifulSoupExtractor(), Allowlist(frozenset()), SystemClock()
        ),
        rules=rules,
        allowlist=Allowlist(frozenset()),
        page_urls=[],
    )


def test_health_index_and_ask_roundtrip(index: InMemoryIndex):
    with TestClient(create_app(make_services(index))) as client:
        assert client.get("/healthz").json()["chunks"] > 0
        assert "Bureaucracy Navigator" in client.get("/").text
        body = client.post(
            "/ask",
            json={"question": "Innerhalb wie vieler Tage muss ich mich nach dem Einzug anmelden?"},
        ).json()
        assert body["kind"] == "answer"
        assert body["sentences"][0]["citations"] == [1]
        assert body["sources"][0]["url"].endswith("/anmeldung/")
        assert body["citation_precision"] == 1.0


def test_refusal_shape_and_validation(index: InMemoryIndex):
    with TestClient(create_app(make_services(index))) as client:
        body = client.post("/ask", json={"question": "zzzz qqqq"}).json()
        assert body["kind"] == "refusal"
        assert body["where_to_ask"]
        assert client.post("/ask", json={"question": "a"}).status_code == 422


def test_checklist_endpoint(index: InMemoryIndex):
    with TestClient(create_app(make_services(index))) as client:
        body = client.post(
            "/checklist",
            json={
                "language": "en",
                "facts": {"moves_to_germany": True, "move_in_date": "2027-03-01"},
            },
        ).json()
        assert body == [
            {
                "step_id": "register-address",
                "title": "Register your address",
                "source_url": "https://x",
                "due": "2027-03-15",
                "rule_id": "anmeldung",
            }
        ]
