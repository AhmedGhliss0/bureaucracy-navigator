"""HTTP entrypoint. Handlers parse, call a use case, serialise. No logic lives here."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import date
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field, field_validator

from navigator.application.ask import sources_summary
from navigator.domain.checklist import FactValue, build_checklist, coerce_fact
from navigator.domain.models import Answer, Language, Refusal
from navigator.entrypoints.container import Services, build
from navigator.entrypoints.web import INDEX_HTML

EXCERPT_CHARS = 280


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class SourceOut(BaseModel):
    number: int
    url: str
    heading: str
    excerpt: str


class SentenceOut(BaseModel):
    text: str
    citations: list[int]
    quotes: list[str]


class AnswerOut(BaseModel):
    kind: Literal["answer"] = "answer"
    language: Language
    sentences: list[SentenceOut]
    sources: list[SourceOut]
    source_urls: list[str]
    citation_precision: float


class RefusalOut(BaseModel):
    kind: Literal["refusal"] = "refusal"
    language: Language
    reason: str
    message: str
    where_to_ask: list[str]
    top_score: float
    threshold: float


class ChecklistRequest(BaseModel):
    language: Language = Language.EN
    facts: dict[str, str | int | bool | date] = Field(default_factory=dict)

    @field_validator("facts")
    @classmethod
    def _coerce_strings(cls, facts: dict[str, FactValue]) -> dict[str, FactValue]:
        # JSON has no date type; "2027-03-01" arrives as a string and must become a date
        # before the rules engine computes deadlines from it.
        return {key: coerce_fact(value) for key, value in facts.items()}


class ChecklistStepOut(BaseModel):
    step_id: str
    title: str
    source_url: str
    due: date | None
    rule_id: str


_REFUSAL_MESSAGES = {
    Language.DE: (
        "Dazu finde ich in den offiziellen Quellen keine belastbare Antwort. "
        "Bitte wenden Sie sich an die zuständige Stelle."
    ),
    Language.EN: (
        "I could not find a reliable answer to this in the official sources. "
        "Please ask the responsible authority."
    ),
}


def get_services(request: Request) -> Services:
    found: Services = request.app.state.services
    return found


ServicesDep = Annotated[Services, Depends(get_services)]


def create_app(services: Services | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.services = services or build()
        try:
            yield
        finally:
            with suppress(Exception):
                app.state.services.close()

    app = FastAPI(title="Bureaucracy Navigator", version="0.1.0", lifespan=lifespan)

    @app.get("/healthz")
    def healthz(svc: ServicesDep) -> dict[str, str | int]:
        return {"status": "ok", "chunks": svc.index.count_chunks(), "store": svc.settings.store}

    @app.get("/", response_class=HTMLResponse)
    def index() -> str:
        return INDEX_HTML

    @app.post("/ask", response_model=AnswerOut | RefusalOut)
    def ask(body: AskRequest, svc: ServicesDep) -> AnswerOut | RefusalOut:
        result = svc.pipeline.ask(body.question)
        if isinstance(result, Refusal):
            return RefusalOut(
                language=result.language,
                reason=result.reason,
                message=_REFUSAL_MESSAGES[result.language],
                where_to_ask=list(result.where_to_ask),
                top_score=result.top_score,
                threshold=svc.pipeline.config.refusal_threshold,
            )
        return _answer_out(result)

    @app.post("/checklist", response_model=list[ChecklistStepOut])
    def checklist(body: ChecklistRequest, svc: ServicesDep) -> list[ChecklistStepOut]:
        facts: dict[str, FactValue] = dict(body.facts)
        steps = build_checklist(svc.rules, facts, body.language)
        return [
            ChecklistStepOut(
                step_id=s.step_id,
                title=s.title,
                source_url=s.source_url,
                due=s.due,
                rule_id=s.rule_id,
            )
            for s in steps
        ]

    return app


def _answer_out(answer: Answer) -> AnswerOut:
    cited = {c for s in answer.sentences for c in s.citations}
    valid = set(range(1, len(answer.sources) + 1))
    return AnswerOut(
        language=answer.language,
        sentences=[
            SentenceOut(text=s.text, citations=list(s.citations), quotes=list(s.quotes))
            for s in answer.sentences
        ],
        sources=[
            SourceOut(
                number=i,
                url=chunk.document_url,
                heading=" > ".join(chunk.heading_path),
                excerpt=chunk.text[:EXCERPT_CHARS],
            )
            for i, chunk in enumerate(answer.sources, start=1)
        ],
        source_urls=list(sources_summary(answer)),
        citation_precision=len(cited & valid) / len(cited) if cited else 0.0,
    )


app = create_app()
