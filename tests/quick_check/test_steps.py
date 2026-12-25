"""The calculation shown beside each check must lead to the ratio of the check."""

import re
from math import pi, sqrt

import pytest
from random_cases import DEAD, actions_report, beam_report, forces_report

from strasio.codes.nbr7190 import structural_class
from strasio.core import Member, RectangularSection, Supports
from strasio.quick_check import check_beam
from strasio.quick_check._steps import _WRITERS

FUNCTIONS = {"abs": abs, "max": max, "min": min, "pi": pi, "sqrt": sqrt}

# Value of one unit of the program in kN and m.
TO_KN_AND_M = {
    "": 1,
    "mm": 1e-3,
    "mm2": 1e-6,
    "mm3": 1e-9,
    "mm4": 1e-12,
    "N": 1e-3,
    "N mm": 1e-6,
    "N/mm": 1,
    "MPa": 1e3,
    "mm/N": 1,
    "kg/mm3": 1e9,
    "N/kg": 1e-3,
}


def _evaluate(step, scale):
    values = {item.symbol: item.value * scale[item.unit] for item in step.inputs}
    return eval(step.formula, {"__builtins__": {}}, FUNCTIONS | values)


def _verify(report):
    one = dict.fromkeys(TO_KN_AND_M, 1)
    for check in report.checks:
        known = {}
        assert check.steps
        for step in check.steps:
            assert step.result.symbol not in known, "each symbol has one meaning in a check"
            if step.formula:
                assert _evaluate(step, one) == pytest.approx(step.result.value, rel=1e-9, abs=1e-12)
                # The formula only holds in another system if every unit is right.
                expected = step.result.value * TO_KN_AND_M[step.result.unit]
                assert _evaluate(step, TO_KN_AND_M) == pytest.approx(expected, rel=1e-9, abs=1e-15)
                used = set(re.findall(r"[A-Za-z_]\w*", step.formula)) - set(FUNCTIONS)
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
