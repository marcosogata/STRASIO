"""Sentences and columns that summarise a report."""

import re

from strasio.core.report import Check, Report, Stage, Step
from strasio.text.formulas import numbers, system_of
from strasio.text.portuguese import check_name, step_name
from strasio.text.units import number, quantity

_MASCULINE = {"maximum length", "shear"}


def percentage(ratio: float) -> str:
    """Utilisation. Never shows 100% for a check that fails."""
    percent = 100 * ratio
    if percent > 999:
        return ">999%"
    if ratio > 1 and percent < 100.5:
        return ">100%"
    return f"{number(percent, 0)}%"


def verdict(report: Report) -> str:
    return "Passa" if report.passes else "Não passa"


def governing(report: Report) -> str:
    """Sentence such as "Governa a flecha final líquida, com 66% do limite."."""
    check = report.governing
    article = "o" if check.name in _MASCULINE else "a"
    name = check_name(check.name)
    return (
        f"Governa {article} {name[0].lower()}{name[1:]}, com {percentage(check.ratio)} do limite."
    )


def demand_and_limit(check: Check) -> str:
    """Value and limit in the units of the screen. Empty for sums of effects."""
    if check.demand is not None and check.capacity is not None:
        demand, capacity, unit = check.demand, check.capacity, check.unit
        if check.name == "minimum area":
            return _at_least(capacity / 100, demand / 100, "cm²")
        if check.name == "minimum thickness":
            return _at_least(capacity / 10, demand / 10, "cm")
    elif check.steps and check.steps[-1].formula.count("/") == 1:
        first, second = check.steps[-1].inputs
        demand, capacity, unit = first.value, second.value, first.unit
    else:
        return "–"
    decimals = 2 if unit == "MPa" else 1
    text = f"{number(demand, decimals)} / {number(capacity, decimals)}"
    return f"{text} {unit}" if unit else text


def _at_least(value: float, minimum: float, unit: str) -> str:
    return f"{number(value)} {'≥' if value >= minimum else '<'} {number(minimum)} {unit}"


def summary_steps(check: Check) -> list[tuple[str, str]]:
    """Name and calculation of the steps that matter most, for a small panel.

    These are the formulas of the check itself and the calculated values they use.
    """
    own = [step for step in check.steps if step.stage is Stage.CHECK]
    used = {item.symbol for step in own for item in step.inputs}
    chosen = [
        step
        for step in check.steps
        if step.formula
        and (
            step.stage is Stage.CHECK
            or (step.result.symbol in used and step.stage is not Stage.MEMBER)
        )
    ]
    return [(step_name(step), _short(step)) for step in chosen]


def _short(step: Step) -> str:
    result = quantity(step.result.value, step.result.unit, system_of(step))
    if step.result.symbol == "ratio":
        result = percentage(step.result.value)
    shown = numbers(step)
    visible = re.sub("<[^>]*>", "", shown)
    # Long formulas do not fit beside the name. The report in PDF shows them.
    return f"{shown} = {result}" if shown and len(visible) <= 34 else result
