"""Crawling use case: fetch allow-listed pages, extract sections, hash content.

The allow-list check happens here, before any fetch, so an adapter cannot be tricked into
fetching an arbitrary URL. Politeness (robots.txt, rate limits) is the fetcher's job.
"""

from __future__ import annotations

import hashlib
from collections.abc import Sequence
from dataclasses import dataclass, field

from navigator.application.ports import Clock, PageFetcher, SectionExtractor
from navigator.domain.allowlist import Allowlist
from navigator.domain.language import detect_language
from navigator.domain.models import Document, Language

HTTP_OK = 200


@dataclass(frozen=True, slots=True)
class CrawlFailure:
    url: str
    reason: str


@dataclass(slots=True)
class CrawlReport:
    documents: list[Document] = field(default_factory=list)
    failures: list[CrawlFailure] = field(default_factory=list)


@dataclass(slots=True)
class Crawler:
    fetcher: PageFetcher
    extractor: SectionExtractor
    allowlist: Allowlist
    clock: Clock

    def crawl(self, urls: Sequence[str]) -> CrawlReport:
        report = CrawlReport()
        for url in urls:
            if not self.allowlist.allows(url):
                report.failures.append(CrawlFailure(url, "host not in allow-list"))
                continue
            document = self._crawl_one(url, report)
            if document is not None:
                report.documents.append(document)
        return report

    def _crawl_one(self, url: str, report: CrawlReport) -> Document | None:
        page = self.fetcher.fetch(url)
        if page.status_code != HTTP_OK:
            report.failures.append(CrawlFailure(url, f"http {page.status_code}"))
            return None
        if not self.allowlist.allows(page.final_url):
            report.failures.append(
                CrawlFailure(url, f"redirected off allow-list to {page.final_url}")
            )
            return None
        title, sections = self.extractor.extract(page.html)
        if not sections:
            report.failures.append(CrawlFailure(url, "no extractable content"))
            return None
        text = "\n".join(s.text for s in sections)
        return Document(
            url=url,
            title=title,
            language=_page_language(title, text),
            content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
            fetched_at=self.clock.now(),
            sections=tuple(sections),
        )


def _page_language(title: str, text: str) -> Language:
    # Pages are long enough that the first 2000 characters decide reliably.
    return detect_language((title + "\n" + text)[:2000], default=Language.DE)
