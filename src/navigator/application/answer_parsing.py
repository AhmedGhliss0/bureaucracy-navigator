"""Parse the generator's JSON into domain sentences, tolerating the usual model sloppiness
(code fences, prose before or after the JSON). Anything that cannot be parsed is treated as
"no sentences", which the pipeline turns into a refusal rather than an unverified answer."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field, ValidationError

from navigator.domain.models import Sentence

MAX_QUOTE_CHARS = 300


class _LlmSentence(BaseModel):
    text: str = Field(min_length=1)
    citations: list[int] = Field(default_factory=list)
    quotes: list[str] = Field(default_factory=list)


class _LlmAnswer(BaseModel):
    sentences: list[_LlmSentence] = Field(default_factory=list)


def parse_llm_answer(raw: str) -> tuple[Sentence, ...]:
    """Return the sentences the model produced, or an empty tuple when unparseable."""
    payload = _extract_json_object(raw)
    if payload is None:
        return ()
    try:
        answer = _LlmAnswer.model_validate(payload)
    except ValidationError:
        return ()
    return tuple(
        Sentence(
            text=s.text.strip(),
            citations=tuple(sorted(set(s.citations))),
            quotes=tuple(q.strip()[:MAX_QUOTE_CHARS] for q in s.quotes if q.strip()),
        )
        for s in answer.sentences
        if s.text.strip()
    )


def _extract_json_object(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.removeprefix("json").strip()
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        loaded: object = json.loads(text[start : end + 1])
    except json.JSONDecodeError:
        return None
    return loaded if isinstance(loaded, dict) else None
