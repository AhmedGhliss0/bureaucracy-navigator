from navigator.adapters.extraction import BeautifulSoupExtractor

HTML = """
<html><head><title>Anmeldung einer Wohnung - Service Berlin</title></head>
<body>
<nav><a href="/">Start</a><a href="/suche">Suche</a></nav>
<main>
  <h1>Anmeldung einer Wohnung</h1>
  <p>Wer eine Wohnung bezieht, hat sich innerhalb von zwei Wochen nach dem Einzug anzumelden.</p>
  <h2>Erforderliche Unterlagen</h2>
  <ul>
    <li>Personalausweis oder Reisepass, bei Kindern Geburtsurkunde</li>
    <li>Wohnungsgeberbestätigung des Vermieters</li>
  </ul>
  <h2>Gebühren</h2>
  <p>keine</p>
  <p>Für die Anmeldung einer Wohnung fallen keine Gebühren an.</p>
</main>
<footer><p>Impressum Datenschutz Kontakt Barrierefreiheit</p></footer>
</body></html>
"""


def test_extracts_title_sections_and_drops_boilerplate():
    title, sections = BeautifulSoupExtractor().extract(HTML)
    assert title == "Anmeldung einer Wohnung"
    assert [s.heading_path for s in sections] == [
        ("Anmeldung einer Wohnung",),
        ("Anmeldung einer Wohnung", "Erforderliche Unterlagen"),
        ("Anmeldung einer Wohnung", "Gebühren"),
    ]
    joined = " ".join(s.text for s in sections)
    assert "Impressum" not in joined
    assert "Suche" not in joined
    assert "Wohnungsgeberbestätigung" in sections[1].text
    # "keine" alone is below the minimum length and is dropped on purpose
    assert sections[2].text == "Für die Anmeldung einer Wohnung fallen keine Gebühren an."
