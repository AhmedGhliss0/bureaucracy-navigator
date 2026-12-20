# ADR 0002: Allow-listed crawler with explicit HTML extraction

Date: 2026-12-18   Status: accepted 2026-12-20   Author: Ahmed Ghliss (drafted with Claude)

## Context

The whole promise of the product is "answers only from official sources". That promise is
decided here, at ingestion: what may be fetched, how text is pulled out of the HTML, and how a
page is recognised as changed. The pages are server-rendered government sites
(service.berlin.de, bamf.de, bundesgesundheitsministerium.de) with heavy navigation chrome and
a clear heading structure.

Constraints: politeness towards public servers, no circumvention of access controls, keep the
heading hierarchy because chunking (ADR-0003) depends on it, deterministic output so tests can
assert on it, zero cost.

## Options considered

1. **BeautifulSoup with explicit boilerplate removal and a heading stack.** Drop `nav`,
   `footer`, `header`, `aside`, `form`, `script`, `style`, `svg`, `iframe` and ARIA landmark
   roles, take `main` or `article` as root, walk `h1`–`h4` to build a heading path, collect
   `p`, `li`, `td`, `th`, `dd`, `dt`, `blockquote` text of at least 25 characters. Pros:
   deterministic, every rule is a test, heading paths come for free. Cons: a new site layout
   may need a new rule.
2. **trafilatura (or readability) main-content extraction.** Pros: strong generic boilerplate
   removal. Cons: its text output flattens the heading hierarchy or needs a second pass to
   recover it; one more dependency whose heuristics I cannot explain in an interview. Rejected
   for now; worth a comparison row if a new site breaks option 1.
3. **Headless browser (Playwright).** Pros: handles JavaScript-rendered pages and, as a side
   effect, some bot walls. Cons: the target pages are server-rendered, so this buys nothing;
   and passing a bot wall is circumvention of an access control, which this project does not
   do. Rejected.

## Decision

Option 1, behind an allow-list. `sources/allowlist.yaml` names the hosts and the exact pages;
the crawler checks the host before the request and again after redirects. `HttpxFetcher` reads
`robots.txt` per host, waits two seconds between requests to the same host and sends a
descriptive user agent with a contact address. A page's content hash is the SHA-256 of its
extracted text; an unchanged hash skips re-indexing.

make-it-in-germany.com answered with a Radware "verifying your browser" page. The page was
removed from the source list rather than fetched by other means; the gap is documented.

## Consequences

Easier: every extraction rule has a unit test on a fixture; the heading path travels with each
chunk into the citation shown to the user; the corpus is reproducible from the allow-list.

Harder: a new source may need a new extraction rule (the BAMF and BMG pages already forced
"title is the `h1` inside `main`, not the first `h1` on the page" and "drop heading-less
sections under 120 characters"). Only eight pages today; the Anmeldung, Blue Card and
insurance topics are covered, tax ID and broadcasting fee are not.

Revisit when a source that matters is JavaScript-rendered, or when the third site-specific
rule appears; then compare option 2 on the same eval set.

## Checkpoint questions

1. *Why check the allow-list twice?* A permitted URL can redirect to a host that is not
   permitted; following it silently would index text from a source the product never promised.
2. *Why hash the extracted text and not the raw HTML?* Government pages change tracking
   parameters, dates in footers and script tags on every build. Hashing the extracted sections
   makes "changed" mean "the content a user would read changed".
3. *Why not fetch through a headless browser when a site blocks the crawler?* The block is the
   site owner's decision about automated access. Respecting it is the same principle as
   respecting robots.txt; a project about trustworthy answers cannot start by ignoring that.
