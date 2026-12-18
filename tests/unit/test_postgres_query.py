from navigator.adapters.postgres.query import or_query


def test_joins_meaningful_words_with_or_and_keeps_umlauts():
    q = or_query("Innerhalb welcher Frist muss ich meine neue Wohnung in Berlin anmelden?")
    assert q.split(" OR ") == [
        "innerhalb",
        "welcher",
        "frist",
        "muss",
        "ich",
        "meine",
        "neue",
        "wohnung",
        "berlin",
        "anmelden",
    ]
    assert "ü" in or_query("Wie hoch ist die Gebühr?")


def test_keeps_numbers_and_deduplicates():
    assert or_query("Mindestgehalt 2026 2026 Blaue Karte") == (
        "mindestgehalt OR 2026 OR blaue OR karte"
    )


def test_falls_back_to_the_raw_question_when_nothing_survives():
    assert or_query("a b") == "a b"
