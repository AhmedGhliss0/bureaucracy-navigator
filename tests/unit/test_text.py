from navigator.domain.text import (
    content_tokens,
    normalise,
    numbers,
    split_sentences,
    tokens,
    word_count,
)


def test_normalise_strips_accents_and_case():
    assert normalise("Gebühren für Anmeldung") == "gebuhren fur anmeldung"


def test_tokens_and_content_tokens():
    assert tokens("Die Anmeldung, 14 Tage!") == ["die", "anmeldung", "14", "tage"]
    assert content_tokens("Die Anmeldung, 14 Tage!") == {"anmeldung", "14", "tage"}


def test_numbers_keep_separators():
    assert numbers("100,00 Euro and 45.934,20 and 14 Tage") == {"100,00", "45.934,20", "14"}


def test_split_sentences_conservative():
    text = "Sie melden sich an. Das dauert z.B. nur Minuten. Fertig!"
    assert split_sentences(text) == [
        "Sie melden sich an.",
        "Das dauert z.B. nur Minuten.",
        "Fertig!",
    ]


def test_word_count():
    assert word_count("one two  three\nfour") == 4
