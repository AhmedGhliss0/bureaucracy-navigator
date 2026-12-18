"""Source allow-list (ADR-0002). Trust comes from provenance, so the crawler refuses any host
that is not listed. The rule lives in the domain so that no adapter can bypass it."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlsplit


@dataclass(frozen=True, slots=True)
class Allowlist:
    hosts: frozenset[str]

    def allows(self, url: str) -> bool:
        """Exact host match after lowercasing and dropping a leading "www."."""
        host = _canonical_host(url)
        return bool(host) and host in {_strip_www(h) for h in self.hosts}


def _canonical_host(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme not in {"http", "https"}:
        return ""
    return _strip_www(parts.hostname or "")


def _strip_www(host: str) -> str:
    host = host.lower()
    return host.removeprefix("www.")
