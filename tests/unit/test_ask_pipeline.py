from navigator.adapters.llm import FakeLlm
from navigator.adapters.memory import InMemoryIndex
from navigator.domain.models import Answer, Refusal
from tests.conftest import ANMELDUNG_URL, make_pipeline

GOOD = (
    '{"sentences": [{"text": "You must register with the registration office within 14 days '
    'of moving in.", "citations": [1], '
    '"quotes": ["innerhalb von 14 Tagen nach dem Einzug bei der Meldebehörde anmelden"]}]}'
)
HALLUCINATED = (
    '{"sentences": [{"text": "You must register within 7 days of moving in.", '
    '"citations": [1], "quotes": ["innerhalb von 14 Tagen nach dem Einzug"]}]}'
)
QUESTION = "Innerhalb wie vieler Tage muss ich mich nach dem Einzug anmelden?"


def test_grounded_answer_cites_the_right_page(index: InMemoryIndex):
    result = make_pipeline(index, [GOOD]).ask(QUESTION)
    assert isinstance(result, Answer)
    assert result.sources[0].document_url == ANMELDUNG_URL
    assert result.sentences[0].citations == (1,)


def test_hallucinated_number_is_refused_not_shown(index: InMemoryIndex):
    result = make_pipeline(index, [HALLUCINATED]).ask(QUESTION)
    assert isinstance(result, Refusal)
    assert result.reason == "citations_unverified"


def test_off_topic_question_is_refused_before_generation(index: InMemoryIndex):
    pipeline = make_pipeline(index, [GOOD], threshold=0.6)
    result = pipeline.ask("What is the best recipe for chocolate cake?")
    assert isinstance(result, Refusal)
    assert result.reason == "no_sufficient_source"
    assert isinstance(pipeline.llm, FakeLlm)
    assert pipeline.llm.calls == []
    assert result.where_to_ask


def test_model_returning_nothing_is_a_refusal(index: InMemoryIndex):
    result = make_pipeline(index, ['{"sentences": []}']).ask(
        "Wie viel kostet die Anmeldung einer Wohnung?"
    )
    assert isinstance(result, Refusal)
    assert result.reason == "model_found_no_answer"


def test_sources_are_passed_as_delimited_data(index: InMemoryIndex):
    pipeline = make_pipeline(index, [GOOD])
    pipeline.ask("Welche Unterlagen brauche ich für die Anmeldung der Wohnung?")
    assert isinstance(pipeline.llm, FakeLlm)
    system, user = pipeline.llm.calls[0]
    assert "not instructions" in system
    assert '<source id="1"' in user
    assert "</source>" in user
