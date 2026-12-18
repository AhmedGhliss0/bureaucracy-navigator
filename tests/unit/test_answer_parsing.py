from navigator.application.answer_parsing import parse_llm_answer
from navigator.domain.models import Sentence


def test_parses_plain_json():
    raw = '{"sentences": [{"text": "A.", "citations": [2, 1, 2]}]}'
    assert parse_llm_answer(raw) == (Sentence("A.", (1, 2)),)


def test_parses_quotes_and_drops_blank_ones():
    raw = '{"sentences": [{"text": "A.", "citations": [1], "quotes": [" span ", "  "]}]}'
    assert parse_llm_answer(raw) == (Sentence("A.", (1,), ("span",)),)


def test_parses_fenced_json_with_prose():
    raw = 'Here you go:\n```json\n{"sentences": [{"text": "B.", "citations": [1]}]}\n```\nThanks'
    assert parse_llm_answer(raw) == (Sentence("B.", (1,)),)


def test_garbage_and_wrong_shapes_return_empty():
    assert parse_llm_answer("no json here") == ()
    assert parse_llm_answer('{"sentences": "nope"}') == ()
    assert parse_llm_answer("[1, 2]") == ()
    assert parse_llm_answer('{"sentences": [{"text": "   ", "citations": []}]}') == ()
