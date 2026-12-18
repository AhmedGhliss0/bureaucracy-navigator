"""Polite HTTP fetcher: identifies itself, honours robots.txt, rate-limits per host.

Why robots.txt here and not in the use case: it needs a network round trip and caching per
host, which is adapter territory; the allow-list decision stays in the use case.
"""

from __future__ import annotations

import time
from datetime import UTC, datetime
from urllib import robotparser
from urllib.parse import urlsplit

import httpx

from navigator.domain.models import FetchedPage

DEFAULT_USER_AGENT = (
    "bureaucracy-navigator/0.1 (+https://github.com/AhmedGhliss0/bureaucracy-navigator; "
    "research crawler, contact: ahmedghliss25@gmail.com)"
)
HTTP_FORBIDDEN_BY_ROBOTS = 999


class HttpxFetcher:
    def __init__(
        self,
        *,
        user_agent: str = DEFAULT_USER_AGENT,
        min_seconds_between_requests: float = 2.0,
        timeout_seconds: float = 20.0,
        client: httpx.Client | None = None,
    ) -> None:
        self._client = client or httpx.Client(
            headers={"User-Agent": user_agent, "Accept-Language": "de,en;q=0.8"},
            timeout=timeout_seconds,
            follow_redirects=True,
        )
        self._user_agent = user_agent
        self._min_gap = min_seconds_between_requests
        self._last_request_at: dict[str, float] = {}
        self._robots: dict[str, robotparser.RobotFileParser | None] = {}

    def fetch(self, url: str) -> FetchedPage:
        host = urlsplit(url).netloc
        if not self._robots_allow(host, url):
            return FetchedPage(url, url, HTTP_FORBIDDEN_BY_ROBOTS, "", datetime.now(tz=UTC))
        self._respect_rate_limit(host)
        response = self._client.get(url)
        return FetchedPage(
            url=url,
            final_url=str(response.url),
            status_code=response.status_code,
            html=response.text if response.status_code == httpx.codes.OK else "",
            fetched_at=datetime.now(tz=UTC),
        )

    def _robots_allow(self, host: str, url: str) -> bool:
        if host not in self._robots:
            self._robots[host] = self._load_robots(host, url)
        parser = self._robots[host]
        return parser is None or parser.can_fetch(self._user_agent, url)

    def _load_robots(self, host: str, url: str) -> robotparser.RobotFileParser | None:
        scheme = urlsplit(url).scheme
        parser = robotparser.RobotFileParser()
        try:
            response = self._client.get(f"{scheme}://{host}/robots.txt")
        except httpx.HTTPError:
            return None  # unreachable robots.txt: treat as absent, as browsers do
        if response.status_code != httpx.codes.OK:
            return None
        parser.parse(response.text.splitlines())
        return parser

    def _respect_rate_limit(self, host: str) -> None:
        last = self._last_request_at.get(host)
        now = time.monotonic()
        if last is not None and now - last < self._min_gap:
            time.sleep(self._min_gap - (now - last))
        self._last_request_at[host] = time.monotonic()
