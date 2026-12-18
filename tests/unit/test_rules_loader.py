from datetime import date
from pathlib import Path

from navigator.adapters.rules_loader import load_rules
from navigator.domain.checklist import build_checklist
from navigator.domain.models import Language

RULES = Path("rules/checklist.yaml")


def test_repository_rules_load_and_produce_dated_steps_for_a_non_eu_employee():
    rules = load_rules(RULES)
    assert rules, "rules/checklist.yaml must define at least one rule"
    facts = {
        "moves_to_germany": True,
        "move_in_date": date(2027, 3, 1),
        "citizenship": "non_eu",
        "employment_start": date(2027, 3, 15),
        "visa_expiry": date(2027, 12, 26),
        "residence_title": "national_visa",
    }
    steps = build_checklist(rules, facts, Language.EN)
    ids = [s.step_id for s in steps]
    assert "register-address" in ids
    assert "choose-health-insurer" in ids
    assert "apply-blue-card" in ids
    due = {s.step_id: s.due for s in steps}
    assert due["register-address"] == date(2027, 3, 15)
    assert due["choose-health-insurer"] == date(2027, 3, 29)
    assert all(s.source_url.startswith("https://") for s in steps)


def test_eu_citizen_gets_no_blue_card_step():
    rules = load_rules(RULES)
    steps = build_checklist(rules, {"moves_to_germany": True, "citizenship": "eu"}, Language.DE)
    assert "apply-blue-card" not in [s.step_id for s in steps]
