"""The calculation shown beside each check must lead to the ratio of the check."""

import re
from math import pi, sqrt
from pathlib import Path

import pytest
from random_cases import DEAD, LIVE, WIND, actions_report, beam_report, forces_report

from strasio.codes.nbr7190 import structural_class
from strasio.codes.nbr7190.deflection import DeflectionLimits
from strasio.core import LoadDuration, Member, RectangularSection, Supports
from strasio.core.report import Stage
from strasio.quick_check import Forces, check_actions, check_beam, check_forces
from strasio.quick_check._steps import _WRITERS

FUNCTIONS = {"abs": abs, "max": max, "min": min, "pi": pi, "sqrt": sqrt}

# Another consistent system: lengths in m and forces in units of 10 kN. No two
# units have the same factor by chance, except the pure numbers.
_M, _10KN = 1e-3, 1e-4
OTHER_SYSTEM = {
    "": 1,
    "mm": _M,
    "mm2": _M**2,
    "mm3": _M**3,
    "mm4": _M**4,
    "N": _10KN,
    "N mm": _10KN * _M,
    "N/mm": _10KN / _M,
    "MPa": _10KN / _M**2,
    "mm/N": _M / _10KN,
    "kg/mm3": 1 / _M**3,
    "N/kg": _10KN,
}


def _evaluate(step, scale):
    values = {item.symbol: item.value * scale[item.unit] for item in step.inputs}
    return eval(step.formula, {"__builtins__": {}}, FUNCTIONS | values)


def _verify(report):
    one = dict.fromkeys(OTHER_SYSTEM, 1)
    for check in report.checks:
        known = {}
        assert check.steps
        for step in check.steps:
            assert step.result.symbol not in known, "each symbol has one meaning in a check"
            if step.formula:
                assert _evaluate(step, one) == pytest.approx(step.result.value, rel=1e-9, abs=1e-12)
                # The formula only holds in another system if every unit is right.
                expected = step.result.value * OTHER_SYSTEM[step.result.unit]
                assert _evaluate(step, OTHER_SYSTEM) == pytest.approx(expected, rel=1e-9, abs=1e-15)
                used = set(re.findall(r"(?<![\w.])[A-Za-z_]\w*", step.formula)) - set(FUNCTIONS)
                assert used == {item.symbol for item in step.inputs}
            for item in step.inputs:
                assert known[item.symbol] == item, "a symbol is written before it is used"
            known[step.result.symbol] = step.result
        last = check.steps[-1]
        assert last.result.symbol == "ratio"
        assert last.result.value == pytest.approx(check.ratio, rel=1e-5, abs=1e-12)
        assert check.clause.endswith(last.clause)
        if check.demand is not None:
            assert _has(known, check.demand) and _has(known, check.capacity)


def _has(known, value):
    return any(abs(item.value) == pytest.approx(value, rel=1e-5) for item in known.values())


@pytest.mark.parametrize("seed", range(150))
def test_steps_of_a_member_under_design_forces(seed):
    _verify(forces_report(seed))


@pytest.mark.parametrize("seed", range(80))
def test_steps_of_a_member_under_actions(seed):
    _verify(actions_report(seed))


@pytest.mark.parametrize("supports", list(Supports))
@pytest.mark.parametrize("seed", range(40))
def test_steps_of_a_beam(supports, seed):
    _verify(beam_report(supports, seed))


def test_every_check_has_steps_and_is_reached():
    """The random cases above must include all the checks."""
    reports = [forces_report(seed) for seed in range(150)]
    reports += [beam_report(Supports.PINNED_PINNED, seed) for seed in range(40)]
    assert {check.name for report in reports for check in report.checks} == set(_WRITERS)


# Symbol, name, unit, stage and clauses. Reviewed by hand against NBR 7190-1:2022.
# "#" stands for the number of the action.
SOURCES = Path(__file__).with_name("steps.txt")


def test_source_of_every_step():
    """Names, units and clauses cannot change without somebody looking at them."""
    reports = [forces_report(seed) for seed in range(300)]
    reports += [actions_report(seed) for seed in range(300)]
    reports += [beam_report(supports, seed) for supports in Supports for seed in range(150)]
    found = {}
    for report in reports:
        for check in report.checks:
            for step in check.steps:
                symbol = re.sub(r"^([NTq]_|[MV]_[xy])\d+$", r"\1#", step.result.symbol)
                key = (symbol, step.name, step.result.unit, step.stage.name)
                found.setdefault(key, set()).add(step.clause)
    lines = [" | ".join([*key, "; ".join(sorted(found[key]))]).strip() for key in sorted(found)]
    assert lines == SOURCES.read_text(encoding="utf-8").splitlines()


def test_limits_given_by_the_user():
    """They are not from Table 21, and any size must work."""
    beam = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    for value, clause in (
        (1e6, ""),
        (1e-5, ""),
        (100, ""),
        (300, "Table 21"),
        (1000 / 3, "Table 21"),
    ):
        limits = DeflectionLimits(instantaneous=value)
        report = check_beam(beam, {DEAD: 3}, 1, limits=limits)
        _verify(report)
        check = report["instantaneous deflection"]
        assert check.steps[-1].result.value == pytest.approx(check.ratio, rel=1e-12)
        assert check.steps[-2].clause == clause
        assert report["final deflection"].steps[-2].clause == "Table 21, INT-08"


def _limit_clauses(supports, limits):
    beam = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    report = check_beam(beam, {DEAD: 1}, 1, supports=supports, limits=limits)
    names = ("instantaneous deflection", "final deflection", "net final deflection")
    return [report[name].steps[-2].clause for name in names]


@pytest.mark.parametrize(
    ("supports", "loose", "strict"),
    [
        (Supports.PINNED_PINNED, (300, 150, 250), (500, 300, 350)),
        (Supports.FIXED_FIXED, (300, 150, 250), (500, 300, 350)),
        (Supports.FIXED_PINNED, (300, 150, 250), (500, 300, 350)),
        (Supports.CANTILEVER, (150, 75, 125), (250, 150, 175)),
    ],
)
def test_table_21_is_cited_only_inside_its_ranges(supports, loose, strict):
    def limits(values, change=0):
        instantaneous, final, net_final = (value + change for value in values)
        return DeflectionLimits(instantaneous=instantaneous, final=final, net_final=net_final)

    fixed = supports in (Supports.FIXED_FIXED, Supports.FIXED_PINNED)
    extra = ", INT-18" if fixed else ""
    assert _limit_clauses(supports, limits(loose, -1)) == [""] * 3
    assert _limit_clauses(supports, limits(loose)) == [f"Table 21{extra}"] * 3
    assert _limit_clauses(supports, limits(strict)) == [f"Table 21, INT-08{extra}"] * 3
    assert _limit_clauses(supports, limits(strict, 1)) == [""] * 3


def test_steps_credit_each_load_to_its_action():
    beam = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    report = check_beam(beam, {DEAD: 1.5, LIVE: 2.5}, 1)
    steps = report["bending"].steps
    found = {step.subject: step.result.value for step in steps if step.subject}
    assert found == {DEAD.name: 1.5, LIVE.name: 2.5, "self-weight": pytest.approx(0.2472, abs=1e-4)}
    forces = {DEAD: Forces(Mx=1e6), LIVE: Forces(Mx=2e6), WIND: Forces(Mx=3e6)}
    steps = check_actions(beam, forces, 1)["bending"].steps
    found = {step.subject: step.result.value for step in steps if step.subject}
    assert found == {DEAD.name: 1e6, LIVE.name: 2e6, WIND.name: 3e6}


def test_lateral_stability_exactly_at_the_limit():
    """Rounding must not lead the steps to the other condition of 6.5.6."""
    member = Member(
        section=RectangularSection(40, 400), material=structural_class("D24"), length=1000
    )
    report = check_forces(
        member, Forces(Mx=1e6), LoadDuration.LONG, 1, unbraced_length=620.8754767085051
    )
    _verify(report)


def test_unknown_shear_strength_uses_the_compressive_strength():
    timber = structural_class("C24")
    values = {name: getattr(timber, name) for name in timber.__dataclass_fields__}
    beam = Member(
        section=RectangularSection(150, 400),
        material=type(timber)(**{**values, "fv_k": None}),
        length=5000,
    )
    report = check_beam(beam, {DEAD: 1}, 1)
    _verify(report)
    assert "0.12 * fc0_d" in {step.formula for step in report["shear"].steps}
    assert "6.4.2, INT-02" in {step.clause for step in report["shear"].steps}

    hardwood = {**values, "fv_k": None, "wood_type": "hardwood"}
    beam = Member(section=beam.section, material=type(timber)(**hardwood), length=5000)
    report = check_beam(beam, {DEAD: 1}, 1)
    _verify(report)
    assert "0.10 * fc0_d" in {step.formula for step in report["shear"].steps}


def test_steps_name_their_actions():
    report = actions_report(3)
    for check in report.checks:
        for step in check.steps:
            assert bool(step.subject) == step.name.startswith("characteristic ") * (
                step.stage is Stage.LOADS
            )
            if step.subject:
                assert step.subject in check.combination


def test_steps_of_the_reference_beam():
    """Example 8, as printed in the approved model of the calculation report."""
    beam = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    report = check_beam(beam, {DEAD: 500 * 9.81 / 1000}, 2, grouped_permanent=True)

    def value(check, symbol):
        return {step.result.symbol: step.result.value for step in report[check].steps}[symbol]

    assert value("bending", "q_2") == pytest.approx(0.247, abs=5e-4)
    assert value("bending", "q_d") == pytest.approx(6.955, abs=1e-3)
    assert value("bending", "M_xd") == pytest.approx(21.74e6, rel=1e-3)
    assert value("bending", "W_x") == pytest.approx(4.00e6)
    assert value("bending", "sigma_x") == pytest.approx(5.43, abs=5e-3)
    assert value("bending", "fm_d") == pytest.approx(9.26, abs=5e-3)
    assert value("shear", "V_yd") == pytest.approx(17390, abs=5)
    assert value("shear", "tau") == pytest.approx(0.43, abs=5e-3)
    assert value("lateral stability", "beta_M") == pytest.approx(11.1, abs=0.05)
    assert value("lateral stability", "n_1max") == pytest.approx(57.8, abs=0.05)
    assert value("net final deflection", "delta_M") == pytest.approx(4.76, abs=5e-3)
    assert value("net final deflection", "delta_V") == pytest.approx(0.46, abs=5e-3)
    assert value("net final deflection", "delta_net") == pytest.approx(9.40, abs=5e-3)
