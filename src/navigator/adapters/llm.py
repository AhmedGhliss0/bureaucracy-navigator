"""LLM provider adapters behind the LlmProvider port.

OpenAI-compatible chat completions cover Mistral and Groq (both have free tiers); Ollama
covers local development; FakeLlm scripts responses for tests. Retries are deliberately
minimal: one retry on 429/5xx with a short pause, because free tiers rate-limit hard and the
pipeline prefers an honest refusal over a long wait.
"""

from __future__ import annotations

import time
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any

import httpx

MISTRAL_BASE_URL = "https://api.mistral.ai/v1"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
OLLAMA_BASE_URL = "http://localhost:11434"

_RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})


@dataclass(frozen=True, slots=True)
class GenerationOptions:
    """Sampling and retry knobs shared by the HTTP providers. Temperature 0 because the
    output is parsed JSON with citations, not prose to enjoy."""

    temperature: float = 0.0
    max_tokens: int = 700
    retry_pause_seconds: float = 2.0


class FakeLlm:
    """Returns scripted responses in order; repeats the last one. Records every prompt."""

    def __init__(self, responses: Sequence[str]) -> None:
        if not responses:
            raise ValueError("at least one response is required")
        self._responses: Iterator[str] = iter(responses)
        self._last = responses[-1]
        self.calls: list[tuple[str, str]] = []

    def complete(self, *, system: str, user: str) -> str:
        self.calls.append((system, user))
        return next(self._responses, self._last)


class OpenAICompatibleLlm:
    """Chat completions in the OpenAI wire format (Mistral, Groq, many others)."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        model: str,
        options: GenerationOptions | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self._client = client or httpx.Client(base_url=base_url, timeout=60.0)
        self._headers = {"Authorization": f"Bearer {api_key}"}
        self._model = model
        self._options = options or GenerationOptions()

    def complete(self, *, system: str, user: str) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "temperature": self._options.temperature,
            "max_tokens": self._options.max_tokens,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        body = _post_with_one_retry(
            self._client, "/chat/completions", payload, self._headers, self._options
        )
        content: str = body["choices"][0]["message"]["content"]
        return content


class OllamaLlm:
    def __init__(
        self,
        *,
        model: str,
        base_url: str = OLLAMA_BASE_URL,
        options: GenerationOptions | None = None,
        client: httpx.Client | None = None,
    ) -> None:
        self._client = client or httpx.Client(base_url=base_url, timeout=120.0)
        self._model = model
        self._options = options or GenerationOptions()

    def complete(self, *, system: str, user: str) -> str:
        payload: dict[str, Any] = {
            "model": self._model,
            "stream": False,
            "format": "json",
            "options": {"temperature": self._options.temperature},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        body = _post_with_one_retry(self._client, "/api/chat", payload, {}, self._options)
        content: str = body["message"]["content"]
        return content


def _post_with_one_retry(
    client: httpx.Client,
    path: str,
    payload: dict[str, Any],
    headers: dict[str, str],
    options: GenerationOptions,
) -> dict[str, Any]:
    response = client.post(path, json=payload, headers=headers)
    if response.status_code in _RETRY_STATUSES:
        time.sleep(options.retry_pause_seconds)
        response = client.post(path, json=payload, headers=headers)
    response.raise_for_status()
    body: dict[str, Any] = response.json()
    return body
