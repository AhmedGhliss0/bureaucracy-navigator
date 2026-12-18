from datetime import UTC, datetime

from navigator.adapters.extraction import BeautifulSoupExtractor
from navigator.application.crawl import Crawler
from navigator.domain.allowlist import Allowlist
from navigator.domain.models import FetchedPage

PAGE = (
    "<html><body><main><h1>Blaue Karte EU</h1>"
    "<p>Die Gebühr beträgt 100,00 Euro für die erstmalige Erteilung.</p></main></body></html>"
)


class FakeFetcher:
    def __init__(self, pages: dict[str, FetchedPage]) -> None:
        self.pages = pages
        self.requested: list[str] = []

    def fetch(self, url: str) -> FetchedPage:
        self.requested.append(url)
        return self.pages[url]


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 12, 18, tzinfo=UTC)


def test_crawler_enforces_allowlist_and_reports_failures():
    ok = "https://service.berlin.de/dienstleistung/324659/"
    redirect = "https://service.berlin.de/moved/"
    broken = "https://service.berlin.de/missing/"
    now = FixedClock().now()
    fetcher = FakeFetcher(
        {
            ok: FetchedPage(ok, ok, 200, PAGE, now),
            redirect: FetchedPage(redirect, "https://elsewhere.example/", 200, PAGE, now),
            broken: FetchedPage(broken, broken, 404, "", now),
        }
    )
    crawler = Crawler(
        fetcher, BeautifulSoupExtractor(), Allowlist(frozenset({"service.berlin.de"})), FixedClock()
    )
    report = crawler.crawl([ok, redirect, broken, "https://not-allowed.example/"])

    assert [d.url for d in report.documents] == [ok]
    assert report.documents[0].title == "Blaue Karte EU"
    assert len(report.documents[0].content_hash) == 64
    reasons = {f.url: f.reason for f in report.failures}
    assert reasons["https://not-allowed.example/"] == "host not in allow-list"
    assert reasons[broken] == "http 404"
    assert "redirected off allow-list" in reasons[redirect]
    assert "https://not-allowed.example/" not in fetcher.requested  # never fetched
