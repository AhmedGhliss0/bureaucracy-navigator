"""The evaluation set is the specification: these tests check its shape on every run, and the
retrieval harness runs only when an indexed Postgres is provided."""

import os
from pathlib import Path

import pytest
import yaml

from navigator.application.evaluate import EvalCase, evaluate_retrieval
from navigator.entrypoints.container import build
from navigator.entrypoints.settings import Settings

CASES = Path("evals/cases.yaml")
ALLOWLIST = Path("sources/allowlist.yaml")
CATEGORIES = {"answerable", "unanswerable", "multi-hop", "german-term", "injection"}
MIN_CASES = 40


def _load() -> list[dict]:
    return yaml.safe_load(CASES.read_text(encoding="utf-8")) or []


def test_eval_cases_have_the_required_shape():
    cases = _load()
    assert len(cases) >= MIN_CASES, "the specification needs at least 40 cases"
    ids = [c["id"] for c in cases]
    assert len(ids) == len(set(ids)), "case ids must be unique"
    allowlist = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8"))
    hosts = {d["host"].removeprefix("www.") for d in allowlist["domains"]}
    for case in cases:
        assert case["category"] in CATEGORIES, case["id"]
        assert case["language"] in {"de", "en"}, case["id"]
        assert len(case["question"]) >= 10, case["id"]
        if case["category"] == "unanswerable":
            assert case.get("gold_url") is None, case["id"]
            assert case["expected"] == "refuse", case["id"]
        else:
            host = case["gold_url"].split("/")[2].removeprefix("www.")
            assert host in hosts, f"{case['id']}: gold_url host not in allow-list"
    counts = {cat: sum(1 for c in cases if c["category"] == cat) for cat in CATEGORIES}
    assert counts["unanswerable"] >= 6
    assert counts["answerable"] >= 15


@pytest.mark.evals
def test_retrieval_against_live_index():
    url = os.environ.get("NAVIGATOR_EVAL_DATABASE_URL")
    if not url:
        pytest.skip(
            "set NAVIGATOR_EVAL_DATABASE_URL to run the harness against an indexed database"
        )
    svc = build(Settings(store="postgres", database_url=url))
    cases = [
        EvalCase(c["id"], c["category"], c["question"], c.get("gold_url"), c["expected"])
        for c in _load()
    ]
    report = evaluate_retrieval(svc.pipeline, cases, k=5)
    assert report.stages["fused"].recall() >= 0.6, report.misses
