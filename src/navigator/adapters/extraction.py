"""HTML to sections with BeautifulSoup.

Government pages carry heavy navigation, cookie banners and footers. We drop the usual
boilerplate containers, then walk the remaining headings and text blocks keeping a heading
stack, so every paragraph knows which heading path it belongs to (ADR-0002, ADR-0003).
"""

from __future__ import annotations

from bs4 import BeautifulSoup, Tag

from navigator.domain.models import Section

_DROP_TAGS = (
    "script",
    "style",
    "noscript",
    "nav",
    "footer",
    "header",
    "aside",
    "form",
    "svg",
    "iframe",
)
_DROP_ROLES = ("navigation", "banner", "contentinfo", "search", "dialog")
_TEXT_TAGS = ("p", "li", "td", "th", "dd", "dt", "blockquote")
_HEADING_TAGS = ("h1", "h2", "h3", "h4")
_MIN_TEXT_CHARS = 25


class BeautifulSoupExtractor:
    def extract(self, html: str) -> tuple[str, list[Section]]:
        soup = BeautifulSoup(html, "html.parser")
        for tag in soup.find_all(_DROP_TAGS):
            tag.decompose()
        for tag in soup.find_all(None, {"role": list(_DROP_ROLES)}):
            tag.decompose()
        root = soup.find("main") or soup.find("article") or soup.body or soup
        title = _title(root, soup)

        sections: list[Section] = []
        stack: list[tuple[int, str]] = []
        buffer: list[str] = []

        def flush() -> None:
            if buffer:
                sections.append(Section(tuple(h for _, h in stack), "\n".join(buffer)))
                buffer.clear()

        for element in root.find_all(_HEADING_TAGS + _TEXT_TAGS):
            text = " ".join(element.get_text(" ", strip=True).split())
            if element.name in _HEADING_TAGS:
                flush()
                level = int(element.name[1])
                while stack and stack[-1][0] >= level:
                    stack.pop()
                if text:
                    stack.append((level, text))
                continue
            if len(text) >= _MIN_TEXT_CHARS and not _nested_in_text_tag(element):
                buffer.append(text)
        flush()
        return title, [s for s in sections if _keep(s)]


def _keep(section: Section) -> bool:
    """Drop empty sections and the short heading-less fragments that precede the first
    heading on many portals (language switchers, "skip to content" remnants)."""
    text = section.text.strip()
    if not text:
        return False
    return bool(section.heading_path) or len(text) >= _MIN_ORPHAN_CHARS


_MIN_ORPHAN_CHARS = 120


def _title(root: Tag | BeautifulSoup, soup: BeautifulSoup) -> str:
    """The h1 inside the main content wins; portals often put a navigation or feedback h1
    outside it. Fall back to the document title."""
    h1 = root.find("h1")
    if isinstance(h1, Tag) and h1.get_text(strip=True):
        return " ".join(h1.get_text(" ", strip=True).split())
    if soup.title and soup.title.string:
        return " ".join(soup.title.string.split())
    return ""


def _nested_in_text_tag(element: Tag) -> bool:
    """Skip a <p> inside an <li> we already took, so text is not counted twice."""
    parent = element.parent
    while isinstance(parent, Tag):
        if parent.name in _TEXT_TAGS:
            return True
        parent = parent.parent
    return False
