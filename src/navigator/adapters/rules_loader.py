"""Load checklist rules from YAML into domain objects, validating shape with pydantic."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import yaml
from pydantic import BaseModel, Field

from navigator.domain.checklist import (
    Condition,
    Deadline,
    FactValue,
    Operator,
    Rule,
    StepTemplate,
)
from navigator.domain.models import Language


class _ConditionModel(BaseModel):
    field: str
    op: Operator
    value: str | int | bool | date | list[str | int | bool | date] | None = None


class _DeadlineModel(BaseModel):
    after: str
    days: int


class _StepModel(BaseModel):
    id: str
    title: dict[Language, str]
    source_url: str
    deadline: _DeadlineModel | None = None


class _RuleModel(BaseModel):
    id: str
    when_all: list[_ConditionModel] = Field(default_factory=list)
    when_any: list[_ConditionModel] = Field(default_factory=list)
    steps: list[_StepModel]


class _RulesFile(BaseModel):
    version: str
    rules: list[_RuleModel]


def load_rules(path: Path) -> list[Rule]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    parsed = _RulesFile.model_validate(data)
    return [_to_rule(r) for r in parsed.rules]


def _to_rule(model: _RuleModel) -> Rule:
    return Rule(
        rule_id=model.id,
        when_all=tuple(_to_condition(c) for c in model.when_all),
        when_any=tuple(_to_condition(c) for c in model.when_any),
        steps=tuple(
            StepTemplate(
                step_id=s.id,
                title=dict(s.title),
                source_url=s.source_url,
                deadline=Deadline(s.deadline.after, s.deadline.days) if s.deadline else None,
            )
            for s in model.steps
        ),
    )


def _to_condition(model: _ConditionModel) -> Condition:
    value: FactValue | tuple[FactValue, ...] | None
    value = tuple(model.value) if isinstance(model.value, list) else model.value
    return Condition(field=model.field, operator=model.op, value=value)
