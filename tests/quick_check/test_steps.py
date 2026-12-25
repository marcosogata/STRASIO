"""The calculation shown beside each check must lead to the ratio of the check."""

import random
import re
from math import pi, sqrt

import pytest

from strasio.codes.nbr7190 import clear_wood_class, structural_class
from strasio.codes.nbr7190.deflection import DeflectionLimits
from strasio.codes.nbr8681 import PermanentAction, PermanentType, VariableAction, VariableType
from strasio.core import CircularSection, LoadDuration, Member, RectangularSection, Supports
from strasio.core.beam import max_deflection
from strasio.quick_check import Forces, check_actions, check_beam, check_forces
from strasio.quick_check._steps import _WRITERS

DEAD = PermanentAction("dead", PermanentType.GENERAL_CONSTRUCTION)
LIVE = VariableAction("live load, floor", VariableType.RESIDENTIAL, LoadDuration.LONG)
WIND = VariableAction("wind", VariableType.WIND, LoadDuration.INSTANTANEOUS)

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


def _member(rng):
    size = rng.uniform(60, 300), rng.uniform(60, 500)
    section = RectangularSection(*size) if rng.random() < 0.75 else CircularSection(size[0])
    names = ["C14", "C24", "C40", "D30", "D70"]
    timber = structural_class(rng.choice(names)) if rng.random() < 0.7 else clear_wood_class("D40")
    length = rng.uniform(500, 7000)
    lengths = {}
    if rng.random() < 0.5:
        lengths = {"effective_length_x": 0.8 * length, "effective_length_y": 0.5 * length}
    return Member(section=section, material=timber, length=length, **lengths)


def _forces(rng):
    def pick(size):
        return rng.choice([0, 1, 1]) * rng.uniform(-size, size)

    return Forces(N=pick(8e4), Mx=pick(8e6), My=pick(3e6), Vx=pick(9e3), Vy=pick(9e3), T=pick(1e5))


@pytest.mark.parametrize("seed", range(150))
def test_steps_of_a_member_under_design_forces(seed):
    rng = random.Random(seed)
    member, forces = _member(rng), _forces(rng)
    if forces == Forces():
        forces = Forces(N=1000)
    options = {}
    if rng.random() < 0.3:
        options = {"net_area": 0.8 * member.section.area, "secondary": True}
    if rng.random() < 0.3:
        options["unbraced_length"] = member.length / 3
    duration = rng.choice(list(LoadDuration))
    _verify(check_forces(member, forces, duration, rng.randint(1, 4), **options))


@pytest.mark.parametrize("seed", range(80))
def test_steps_of_a_member_under_actions(seed):
    rng = random.Random(seed)
    actions = {action: _forces(rng) for action in (DEAD, LIVE, WIND)}
    actions[DEAD] = Forces(N=rng.uniform(-3e4, 3e4), Mx=1e5)
    grouped = rng.random() < 0.5
    _verify(check_actions(_member(rng), actions, rng.randint(1, 4), grouped_permanent=grouped))


@pytest.mark.parametrize("supports", list(Supports))
@pytest.mark.parametrize("seed", range(40))
def test_steps_of_a_beam(supports, seed):
    rng = random.Random(seed)
    member = _member(rng)
    loads = {DEAD: rng.uniform(0, 4), LIVE: rng.uniform(0, 4), WIND: rng.uniform(-6, 3)}
    if rng.random() < 0.3:
        del loads[rng.choice([DEAD, LIVE, WIND])]
    options = {"supports": supports, "brittle_finishes": rng.random() < 0.5}
    if supports.has_simple_support and isinstance(member.section, RectangularSection):
        options["bearing_length"] = 100
    if supports is Supports.CANTILEVER:
        options["free_end_braced"] = rng.random() < 0.7
    if rng.random() < 0.3:
        options["limits"] = DeflectionLimits(instantaneous=300, final=200, net_final=250)
    if rng.random() < 0.3:
        options["include_self_weight"] = False
    elif DEAD in loads:
        options["camber"] = max_deflection(loads[DEAD], member, supports) / 2
    if rng.random() < 0.3:
        options["unbraced_length"] = options["unbraced_length_uplift"] = member.length / 4
    _verify(check_beam(member, loads, rng.randint(1, 4), **options))


def test_every_check_has_steps_and_is_reached():
    """The random cases above must include all the checks."""
    reached = set()
    for seed in range(60):
        rng = random.Random(seed)
        member, forces = _member(rng), _forces(rng)
        if forces != Forces():
            report = check_forces(member, forces, LoadDuration.LONG, 1)
            reached |= {check.name for check in report.checks}
    beam = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    report = check_beam(beam, {DEAD: 1, LIVE: 1}, 1, bearing_length=100, brittle_finishes=True)
    reached |= {check.name for check in report.checks}
    assert reached == set(_WRITERS)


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
