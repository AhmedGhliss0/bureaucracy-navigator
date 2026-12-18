"""The polite fetcher against a mock transport: robots.txt, rate limiting, status handling."""

import time

import httpx

from navigator.adapters.fetcher import HTTP_FORBIDDEN_BY_ROBOTS, HttpxFetcher

ROBOTS = "User-agent: *\nDisallow: /private/\n"


def _transport(pages: dict[str, tuple[int, str]]) -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        status, body = pages.get(request.url.path, (404, ""))
        return httpx.Response(status, text=body, headers={"content-type": "text/html"})

    return httpx.MockTransport(handler)


def make_fetcher(pages: dict[str, tuple[int, str]], gap: float = 0.0) -> HttpxFetcher:
    client = httpx.Client(transport=_transport(pages), follow_redirects=True)
    return HttpxFetcher(client=client, min_seconds_between_requests=gap)


def test_fetches_allowed_page_and_blocks_robots_disallowed_path():
    fetcher = make_fetcher(
        {
            "/robots.txt": (200, ROBOTS),
            "/public/page": (200, "<html><body><p>ok</p></body></html>"),
        }
    )
    page = fetcher.fetch("https://example.test/public/page")
    assert page.status_code == 200
    assert "ok" in page.html
    assert page.fetched_at.tzinfo is not None

    blocked = fetcher.fetch("https://example.test/private/secret")
    assert blocked.status_code == HTTP_FORBIDDEN_BY_ROBOTS
    assert blocked.html == ""


def test_missing_robots_means_allowed_and_errors_return_empty_html():
    fetcher = make_fetcher({"/page": (500, "boom")})
    page = fetcher.fetch("https://example.test/page")
    assert page.status_code == 500
    assert page.html == ""


def test_rate_limit_spaces_requests_to_the_same_host():
    fetcher = make_fetcher({"/robots.txt": (404, ""), "/a": (200, "a"), "/b": (200, "b")}, gap=0.2)
    start = time.monotonic()
    fetcher.fetch("https://example.test/a")
    fetcher.fetch("https://example.test/b")
    assert time.monotonic() - start >= 0.2
