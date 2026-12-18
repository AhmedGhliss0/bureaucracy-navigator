from navigator.adapters.memory import InMemoryIndex
from navigator.application.evaluate import EvalCase, evaluate_retrieval
from tests.conftest import ANMELDUNG_URL, BLUE_CARD_URL, make_pipeline


def test_evaluator_scores_stages_and_refusals(index: InMemoryIndex):
    pipeline = make_pipeline(index, ['{"sentences": []}'], threshold=0.6)
    cases = [
        EvalCase(
            "a1",
            "answerable",
            "Wie viele Tage habe ich für die Anmeldung nach dem Einzug?",
            ANMELDUNG_URL,
            "14 Tage",
        ),
        EvalCase(
            "a2",
            "answerable",
            "Wie hoch ist die Gebühr für die Blaue Karte EU als elektronischer Aufenthaltstitel?",
            BLUE_CARD_URL,
            "100 Euro",
        ),
        EvalCase("u1", "unanswerable", "Which chocolate cake recipe is the best?", None, "refuse"),
    ]
    report = evaluate_retrieval(pipeline, cases, k=3)
    assert report.answerable_cases == 2
    assert report.unanswerable_cases == 1
    assert report.stages["lexical"].recall() == 1.0
    assert report.stages["reranked"].recall() == 1.0
    assert report.refusal_accuracy() == 1.0
    row = report.as_markdown_row("fakes")
    assert row.startswith("| fakes | 2 |")
    assert row.count("|") == 8
