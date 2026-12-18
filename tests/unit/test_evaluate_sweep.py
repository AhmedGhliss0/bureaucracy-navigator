from navigator.adapters.memory import InMemoryIndex
from navigator.application.evaluate import EvalCase, evaluate_retrieval
from tests.conftest import ANMELDUNG_URL, make_pipeline


def test_report_records_top_scores_and_renders_a_sweep(index: InMemoryIndex):
    pipeline = make_pipeline(index, ['{"sentences": []}'], threshold=0.6)
    cases = [
        EvalCase(
            "a1",
            "answerable",
            "Wie viele Tage habe ich für die Anmeldung nach dem Einzug?",
            ANMELDUNG_URL,
            "14 Tage",
        ),
        EvalCase("u1", "unanswerable", "Which chocolate cake recipe is the best?", None, "refuse"),
    ]
    report = evaluate_retrieval(pipeline, cases, k=3)

    assert len(report.answerable_top_scores) == 1
    assert len(report.unanswerable_top_scores) == 1
    assert report.answerable_top_scores[0] > report.unanswerable_top_scores[0]

    table = report.as_markdown_sweep(thresholds=[0.05, 0.95])
    lines = table.splitlines()
    assert lines[0].startswith("| threshold |")
    assert lines[2].startswith("| 0.05 | 1.00 |")  # a tiny threshold keeps the answerable case
    assert lines[3].startswith("| 0.95 | 0.00 | 1.00 |")  # a huge one refuses everything
