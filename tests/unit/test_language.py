from navigator.domain.language import detect_language
from navigator.domain.models import Language


def test_detects_german_question():
    assert (
        detect_language("Wie lange habe ich Zeit für die Anmeldung meiner Wohnung?") is Language.DE
    )


def test_detects_english_question():
    assert detect_language("How many days do I have to register my apartment?") is Language.EN


def test_tie_falls_back_to_default():
    assert detect_language("Berlin Blue Card") is Language.EN
    assert detect_language("", default=Language.DE) is Language.DE
