"""Checklist rules engine (ADR-0008).

Legal-procedure logic must be deterministic, reviewable and testable, so it lives in rules
as data interpreted here, never in a prompt. A rule says when it applies (all / any
conditions over the user's facts) and which dated steps it produces. The language model, if
used at all, only renders the resulting steps into prose.

Pattern: Interpreter for the tiny condition language, Specification-style composition of
conditions.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from enum import StrEnum

from navigator.domain.models import Language

FactValue = str | int | bool | date
Facts = Mapping[str, FactValue]


class Operator(StrEnum):
    EQ = "eq"
    NEQ = "neq"
    IN = "in"
    LT = "lt"
    LTE = "lte"
    GT = "gt"
    GTE = "gte"
    IS_SET = "is_set"


@dataclass(frozen=True, slots=True)
class Condition:
    field: str
    operator: Operator
    value: FactValue | tuple[FactValue, ...] | None = None

    def holds(self, facts: Facts) -> bool:
        """Evaluate against the facts. A missing field makes every operator but IS_SET false."""
        if self.operator is Operator.IS_SET:
            return self.field in facts
        if self.field not in facts:
            return False
        actual = facts[self.field]
        if self.operator is Operator.EQ:
            return actual == self.value
        if self.operator is Operator.NEQ:
            return actual != self.value
        if self.operator is Operator.IN:
            return isinstance(self.value, tuple) and actual in self.value
        return _compare(actual, self.operator, self.value)


def _compare(actual: FactValue, operator: Operator, expected: object) -> bool:
    if isinstance(actual, bool) or isinstance(expected, bool):
        return False
    if isinstance(actual, date) and isinstance(expected, date):
        return _ordered(actual, operator, expected)
    if isinstance(actual, int | str) and isinstance(expected, int | str):
        if type(actual) is not type(expected):
            return False
        return _ordered(actual, operator, expected)
    return False


def _ordered(a: date | int | str, operator: Operator, b: date | int | str) -> bool:
    # mypy cannot see that a and b share a type here; comparisons are type-safe at runtime
    # because the caller checked the types.
    if operator is Operator.LT:
        return a < b  # type: ignore[operator]
    if operator is Operator.LTE:
        return a <= b  # type: ignore[operator]
    if operator is Operator.GT:
        return a > b  # type: ignore[operator]
    if operator is Operator.GTE:
        return a >= b  # type: ignore[operator]
    return False


@dataclass(frozen=True, slots=True)
class Deadline:
    """`days` after the date stored in `anchor_field` (for example "move_in_date")."""

    anchor_field: str
    days: int


@dataclass(frozen=True, slots=True)
class StepTemplate:
    step_id: str
    title: Mapping[Language, str]
    source_url: str
    deadline: Deadline | None = None


@dataclass(frozen=True, slots=True)
class Rule:
    rule_id: str
    steps: tuple[StepTemplate, ...]
    when_all: tuple[Condition, ...] = ()
    when_any: tuple[Condition, ...] = ()

    def applies(self, facts: Facts) -> bool:
        if not all(c.holds(facts) for c in self.when_all):
            return False
        return not self.when_any or any(c.holds(facts) for c in self.when_any)


@dataclass(frozen=True, slots=True)
class ChecklistStep:
    step_id: str
    title: str
    source_url: str
    due: date | None
    rule_id: str


def build_checklist(rules: Sequence[Rule], facts: Facts, language: Language) -> list[ChecklistStep]:
    """Evaluate all rules and return dated steps, earliest deadline first, undated last."""
    steps = [
        ChecklistStep(
            step_id=template.step_id,
            title=template.title.get(language) or next(iter(template.title.values())),
            source_url=template.source_url,
            due=_due_date(template.deadline, facts),
            rule_id=rule.rule_id,
        )
        for rule in rules
        if rule.applies(facts)
        for template in rule.steps
    ]
    return sorted(steps, key=lambda s: (s.due is None, s.due or date.max, s.step_id))


def coerce_fact(value: FactValue) -> FactValue:
    """Turn user-supplied strings into typed facts: ISO dates, booleans and integers.

    Shared by the CLI and the API so that "2027-03-01" means the same date everywhere.
    """
    if not isinstance(value, str):
        return value
    lowered = value.strip().lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    if lowered.isdigit():
        return int(lowered)
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return value


def _due_date(deadline: Deadline | None, facts: Facts) -> date | None:
    if deadline is None:
        return None
    anchor = facts.get(deadline.anchor_field)
    if not isinstance(anchor, date):
        return None
    return anchor + timedelta(days=deadline.days)
