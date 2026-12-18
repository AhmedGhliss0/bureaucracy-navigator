"""Shared fixtures: a tiny corpus of synthetic "official" pages and a pipeline wired with fakes.

The corpus is invented, not copied from any website, so unit tests are deterministic and
the repository ships no third-party text.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime

import pytest

from navigator.adapters.embedders import HashEmbedder
from navigator.adapters.llm import FakeLlm
from navigator.adapters.memory import InMemoryIndex
from navigator.adapters.rerankers import OverlapReranker
from navigator.application.ask import AskConfig, AskPipeline
from navigator.application.index import Indexer
from navigator.domain.models import Document, Language, Section

ANMELDUNG_URL = "https://service.example.de/dienstleistung/anmeldung/"
BLUE_CARD_URL = "https://service.example.de/dienstleistung/blaue-karte/"
INSURANCE_URL = "https://www.example-portal.com/en/living/health-insurance"


def make_document(
    url: str, title: str, language: Language, sections: list[tuple[tuple[str, ...], str]]
) -> Document:
    text = "\n".join(t for _, t in sections)
    return Document(
        url=url,
        title=title,
        language=language,
        content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        fetched_at=datetime(2026, 12, 18, 12, 0, tzinfo=UTC),
        sections=tuple(Section(path, text) for path, text in sections),
    )


@pytest.fixture
def corpus() -> list[Document]:
    return [
        make_document(
            ANMELDUNG_URL,
            "Anmeldung einer Wohnung",
            Language.DE,
            [
                (
                    ("Anmeldung einer Wohnung", "Fristen"),
                    "Sie müssen sich innerhalb von 14 Tagen nach dem Einzug bei der Meldebehörde "
                    "anmelden. Die Anmeldung ist kostenlos.",
                ),
                (
                    ("Anmeldung einer Wohnung", "Erforderliche Unterlagen"),
                    "Sie benötigen Ihren Personalausweis oder Reisepass und die "
                    "Wohnungsgeberbestätigung des Vermieters. Das Anmeldeformular erhalten Sie "
                    "vor Ort oder online.",
                ),
                (
                    ("Anmeldung einer Wohnung", "Gebühren"),
                    "Für die Anmeldung fallen keine Gebühren an.",
                ),
            ],
        ),
        make_document(
            BLUE_CARD_URL,
            "Blaue Karte EU beantragen",
            Language.DE,
            [
                (
                    ("Blaue Karte EU", "Voraussetzungen"),
                    "Die Antragstellung ist frühestens 4 Monate vor Ablauf des nationalen Visums "
                    "möglich. Sie benötigen einen Arbeitsvertrag und einen anerkannten "
                    "Hochschulabschluss.",
                ),
                (
                    ("Blaue Karte EU", "Gebühren"),
                    "Die Gebühr für die erstmalige Erteilung als elektronischer Aufenthaltstitel "
                    "beträgt 100,00 Euro.",
                ),
            ],
        ),
        make_document(
            INSURANCE_URL,
            "Health insurance for employees",
            Language.EN,
            [
                (
                    ("Health insurance", "Choosing an insurer"),
                    "Employees must tell their employer which statutory health insurer they chose "
                    "within 14 days of starting the job. Otherwise the employer registers them "
                    "with an insurer of its choice.",
                ),
                (
                    ("Health insurance", "Contributions"),
                    "Contributions are shared between employer and employee and are deducted "
                    "from the salary automatically.",
                ),
            ],
        ),
    ]


@pytest.fixture
def index(corpus: list[Document]) -> InMemoryIndex:
    idx = InMemoryIndex()
    Indexer(idx, HashEmbedder(64)).index_many(corpus)
    return idx


def make_pipeline(
    index: InMemoryIndex, responses: list[str], *, threshold: float = 0.3
) -> AskPipeline:
    return AskPipeline(
        lexical=index,
        vector=index,
        embedder=HashEmbedder(64),
        reranker=OverlapReranker(),
        llm=FakeLlm(responses),
        config=AskConfig(refusal_threshold=threshold, final_sources=3),
    )
