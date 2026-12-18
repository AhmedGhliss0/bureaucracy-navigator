from navigator.domain.citations import verify_citations
from navigator.domain.models import Chunk, Sentence

SOURCES = {
    1: Chunk(
        "c1",
        "u1",
        ("Fristen",),
        "Sie müssen sich innerhalb von 14 Tagen nach dem Einzug anmelden.",
        0,
    ),
    2: Chunk(
        "c2",
        "u2",
        ("Gebühren",),
        "Die Gebühr beträgt 100,00 Euro für den elektronischen Aufenthaltstitel.",
        1,
    ),
}


def test_cross_language_sentence_is_supported_by_a_verbatim_quote():
    sentence = Sentence(
        "You must register within 14 days of moving in.",
        (1,),
        quotes=("innerhalb von 14 Tagen nach dem Einzug anmelden",),
    )
    report = verify_citations([sentence], SOURCES)
    assert report.ok
    assert report.precision == 1.0


def test_quote_that_is_not_in_the_source_is_unsupported():
    sentence = Sentence(
        "You must register within 14 days of moving in.",
        (1,),
        quotes=("innerhalb von 14 Tagen nach der Ankunft",),
    )
    assert verify_citations([sentence], SOURCES).unsupported


def test_number_not_in_source_is_unsupported_even_with_a_quote():
    sentence = Sentence(
        "You must register within 7 days of moving in.",
        (1,),
        quotes=("innerhalb von 14 Tagen nach dem Einzug anmelden",),
    )
    assert verify_citations([sentence], SOURCES).unsupported


def test_same_language_sentence_without_quotes_uses_overlap_fallback():
    sentence = Sentence("Sie müssen sich innerhalb von 14 Tagen nach dem Einzug anmelden.", (1,))
    assert verify_citations([sentence], SOURCES).ok


def test_sentence_without_citation_is_unsupported():
    report = verify_citations([Sentence("The fee is 100,00 Euro.", ())], SOURCES)
    assert report.unsupported
    assert not report.supported


def test_low_overlap_without_quotes_is_unsupported():
    sentence = Sentence("Dogs are friendly animals that like walks.", (1,))
    assert verify_citations([sentence], SOURCES).unsupported


def test_mixed_report_precision():
    sentences = [
        Sentence("Die Gebühr beträgt 100,00 Euro.", (2,)),
        Sentence("Kostenlos ist die Anmeldung niemals.", (1,)),
    ]
    report = verify_citations(sentences, SOURCES)
    assert report.precision == 0.5
    assert not report.ok
