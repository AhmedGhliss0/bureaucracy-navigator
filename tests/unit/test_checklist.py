from datetime import date

from navigator.domain.checklist import (
    Condition,
    Deadline,
    Operator,
    Rule,
    StepTemplate,
    build_checklist,
)
from navigator.domain.models import Language

ANMELDUNG = Rule(
    rule_id="anmeldung",
    when_all=(Condition("moves_to_germany", Operator.EQ, True),),
    steps=(
        StepTemplate(
            "register-address",
            {Language.EN: "Register your address", Language.DE: "Wohnung anmelden"},
            "https://service.example.de/anmeldung",
            Deadline("move_in_date", 14),
        ),
    ),
)
BLUE_CARD = Rule(
    rule_id="blue-card",
    when_all=(
        Condition("citizenship", Operator.IN, ("non_eu",)),
        Condition("visa_expiry", Operator.IS_SET),
    ),
    steps=(
        StepTemplate(
            "apply-blue-card",
            {Language.EN: "Apply for the Blue Card"},
            "https://service.example.de/bk",
        ),
    ),
)


def test_conditions_and_deadline_arithmetic():
    facts = {
        "moves_to_germany": True,
        "move_in_date": date(2027, 3, 1),
        "citizenship": "non_eu",
        "visa_expiry": date(2027, 12, 26),
    }
    steps = build_checklist([ANMELDUNG, BLUE_CARD], facts, Language.DE)
    assert [s.step_id for s in steps] == ["register-address", "apply-blue-card"]
    assert steps[0].due == date(2027, 3, 15)
    assert steps[0].title == "Wohnung anmelden"
    assert steps[1].due is None
    assert steps[1].title == "Apply for the Blue Card"  # only language available


def test_rule_without_matching_facts_produces_nothing():
    assert build_checklist([ANMELDUNG, BLUE_CARD], {"citizenship": "eu"}, Language.EN) == []


def test_comparison_operators_are_type_safe():
    assert Condition("n", Operator.LT, 5).holds({"n": 3})
    assert not Condition("n", Operator.LT, 5).holds({"n": "3"})
    assert not Condition("n", Operator.GT, 1).holds({"n": True})
    assert Condition("d", Operator.LTE, date(2027, 1, 1)).holds({"d": date(2027, 1, 1)})
    assert Condition("x", Operator.NEQ, "a").holds({"x": "b"})
    assert not Condition("missing", Operator.EQ, 1).holds({})


def test_when_any_requires_at_least_one():
    rule = Rule(
        "r",
        steps=(),
        when_any=(Condition("a", Operator.EQ, 1), Condition("b", Operator.EQ, 1)),
    )
    assert rule.applies({"b": 1})
    assert not rule.applies({"a": 0, "b": 0})
