from navigator.domain.allowlist import Allowlist

ALLOW = Allowlist(frozenset({"service.berlin.de", "www.make-it-in-germany.com"}))


def test_exact_host_allowed_with_or_without_www():
    assert ALLOW.allows("https://service.berlin.de/dienstleistung/120686/")
    assert ALLOW.allows("https://make-it-in-germany.com/en/")
    assert ALLOW.allows("https://www.service.berlin.de/x")


def test_other_hosts_and_schemes_refused():
    assert not ALLOW.allows("https://evil.example/service.berlin.de/")
    assert not ALLOW.allows("https://sub.service.berlin.de/")
    assert not ALLOW.allows("ftp://service.berlin.de/")
    assert not ALLOW.allows("not a url")
