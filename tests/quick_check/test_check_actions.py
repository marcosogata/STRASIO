from math import inf

import pytest

from strasio.codes.nbr7190 import structural_class
from strasio.codes.nbr8681 import (
    ExceptionalAction,
    PermanentAction,
    PermanentType,
    VariableAction,
    VariableType,
    ultimate_normal,
)
from strasio.core import CircularSection, LoadDuration, Material, Member, RectangularSection
from strasio.quick_check import Forces, check_actions, check_beam, check_forces

DEAD = PermanentAction("dead", PermanentType.GENERAL_CONSTRUCTION)
LIVE = VariableAction("live", VariableType.RESIDENTIAL, LoadDuration.LONG)
WIND = VariableAction("wind", VariableType.WIND, LoadDuration.INSTANTANEOUS)


@pytest.fixture
def column():
    return Member(
        section=RectangularSection(150, 150), material=structural_class("C24"), length=3000
    )


def _names(report):
    return {check.name for check in report.checks}


def _says(report, text):
    return any(text in item for item in report.not_checked)


def test_example_4_truss_bar(examples):
    given, expected = examples["04"]["input"], examples["04"]["expected"]
    bar = Member(section=RectangularSection(60, 160), material=structural_class("C24"), length=1500)
    roof = VariableAction("roof live", VariableType.STORAGE_GARAGE_OR_ROOF, LoadDuration.LONG)
    forces = {
        PermanentAction("timber", PermanentType.TIMBER_PRECAST_OR_INDUSTRIALISED): Forces(
            N=given["N_timber"] * 1000
        ),
        DEAD: Forces(N=given["N_construction"] * 1000),
        roof: Forces(N=given["N_roof_live"] * 1000),
        WIND: Forces(N=given["N_wind"] * 1000),
    }
    report = check_actions(bar, forces, 1)
    area = bar.section.area
    assert report["tension"].demand == pytest.approx(expected["Sd_GQ"] * 1000 / area)
    assert report["compression"].demand == pytest.approx(-expected["Sd_GW"] * 1000 / area)
    assert "wind" in report["buckling"].combination
    permanent = dict(list(forces.items())[:2])
    grouped = check_actions(bar, permanent, 1, grouped_permanent=True)
    assert grouped["tension"].demand == pytest.approx(expected["Sd_G_grouped"] * 1000 / area)


@pytest.mark.parametrize("grouped", [False, True])
def test_each_check_keeps_its_worst_combination(column, grouped):
    forces = {
        DEAD: Forces(N=-30e3, Mx=0.4e6, Vx=1e3),
        LIVE: Forces(N=-25e3, My=0.5e6, Vy=1.5e3),
        WIND: Forces(N=40e3, Mx=-1.5e6, Vy=-2e3, T=1e5),
    }
    report = check_actions(column, forces, 2, grouped_permanent=grouped)
    worst = {}
    for combination in ultimate_normal([DEAD], [LIVE, WIND], grouped_permanent=grouped):
        factors = dict(combination.factors)
        combined = {
            name: sum(factors.get(a.name, 0) * getattr(f, name) for a, f in forces.items())
            for name in ("N", "Mx", "My", "Vx", "Vy", "T")
        }
        single = check_forces(column, Forces(**combined), combination.duration, 2)
        for check in single.checks:
            worst[check.name] = max(worst.get(check.name, 0), check.ratio)
    assert {check.name: check.ratio for check in report.checks} == pytest.approx(worst)
    assert {"tension", "compression"}.isdisjoint(worst)
    assert {"bending and tension", "bending and compression", "buckling", "torsion"} <= set(worst)


def test_column_solved_by_hand(column):
    forces = {DEAD: Forces(N=-30e3), LIVE: Forces(N=-25e3), WIND: Forces(Mx=1.5e6, Vy=2e3)}
    report = check_actions(column, forces, 1)
    # The live load leads, so kmod = 0.7 even with wind: fc0,d = 10.5 and fm,d = 12 MPa.
    N, M = 1.5 * 30e3 + 1.5 * 25e3, 1.4 * 0.6 * 1.5e6
    kc = 0.5620  # slenderness 69.28, relative slenderness 1.175
    expected = N / 22_500 / (kc * 10.5) + M / 562_500 / 12
    assert expected == pytest.approx(0.808, abs=1e-3)
    assert report["buckling"].ratio == pytest.approx(expected, rel=1e-3)
    assert report.governing.name == "buckling"


def test_the_section_of_the_forces_matters():
    # Mixing the largest moments of two sections passes, but the second section fails.
    beam = Member(
        section=RectangularSection(80, 200), material=structural_class("C24"), length=4000
    )
    mixed = check_actions(beam, {DEAD: Forces(Mx=3.6e6), WIND: Forces(Mx=-6e6)}, 1)
    second = check_actions(beam, {DEAD: Forces(Mx=-1.8e6), WIND: Forces(Mx=-6e6)}, 1)
    assert mixed["bending"].passes
    assert not second["bending"].passes
    assert _says(mixed, "same section")


def test_an_action_without_effect_changes_nothing(column):
    forces = {DEAD: Forces(N=-30e3), LIVE: Forces(N=-25e3)}
    with_wind = check_actions(column, {**forces, WIND: Forces()}, 1)
    assert with_wind["buckling"] == check_actions(column, forces, 1)["buckling"]
    with pytest.raises(ValueError, match="zero"):
        check_actions(column, {DEAD: Forces()}, 1)


def test_agrees_with_check_beam():
    beam = Member(
        section=RectangularSection(80, 200), material=structural_class("C24"), length=4000
    )
    loads = {DEAD: 0.6, LIVE: 0.9, WIND: -1.5}
    from_loads = check_beam(beam, loads, 2, include_self_weight=False)
    forces = {
        action: Forces(Mx=load * 4000**2 / 8, Vy=load * 4000 / 2) for action, load in loads.items()
    }
    from_forces = check_actions(beam, forces, 2)
    for name in ("bending", "shear", "lateral stability"):
        assert from_forces[name].ratio == pytest.approx(from_loads[name].ratio)
        assert from_forces[name].combination == from_loads[name].combination


def test_favourable_permanent_force_is_not_increased(column):
    forces = {DEAD: Forces(N=10e3), WIND: Forces(N=-20e3)}
    report = check_actions(column, forces, 1)
    assert report["compression"].demand == pytest.approx((1.4 * 20e3 - 1.0 * 10e3) / 22_500)


def test_moments_with_opposite_signs_do_not_add_up(column):
    same = check_actions(column, {DEAD: Forces(Mx=1e6), LIVE: Forces(Mx=1e6)}, 1)
    opposite = check_actions(column, {DEAD: Forces(Mx=1e6), LIVE: Forces(Mx=-1e6)}, 1)
    assert opposite["bending"].ratio < same["bending"].ratio


def test_a_rounding_residue_is_not_a_force(column):
    # 1.5 dead + 1.4 wind should be zero but leaves about 1e-17 N, which would turn
    # the bending check into bending and tension or compression.
    first = VariableAction("first", VariableType.WIND, LoadDuration.INSTANTANEOUS)
    forces = {DEAD: Forces(N=0.1 + 0.2, Mx=1e6), first: Forces(N=-0.3 * 1.5 / 1.4)}
    report = check_actions(column, forces, 1)
    for combination in ultimate_normal([DEAD], [first]):
        total = combination.effect({"dead": 0.1 + 0.2, "first": -0.3 * 1.5 / 1.4})
        if 0 < abs(total) < 1e-9:
            break
    else:
        pytest.fail("the example no longer leaves a residue")
    assert "bending" in _names(report)


def test_forces_that_cancel_out_are_rejected(column):
    other = PermanentAction("other", PermanentType.GENERAL_CONSTRUCTION)
    forces = {DEAD: Forces(N=1e3), other: Forces(N=-1e3)}
    with pytest.raises(ValueError, match="cancel"):
        check_actions(column, forces, 1, grouped_permanent=True)
    assert "compression" in _names(check_actions(column, forces, 1))


def test_options_reach_the_checks():
    member = Member(
        section=RectangularSection(40, 200), material=structural_class("C24"), length=3000
    )
    forces = {DEAD: Forces(N=5e3, Mx=0.5e6)}
    plain = check_actions(member, forces, 1)
    assert not plain["minimum thickness"].passes
    assert check_actions(member, forces, 1, secondary=True)["minimum thickness"].passes
    braced = check_actions(member, forces, 1, unbraced_length=500)
    assert braced["lateral stability"].ratio < plain["lateral stability"].ratio
    pulled = {DEAD: Forces(N=5e3)}
    whole = check_actions(member, pulled, 1)["tension"].ratio
    assert check_actions(member, pulled, 1, net_area=4000)["tension"].ratio == pytest.approx(
        2 * whole
    )
    wet = check_actions(member, pulled, 3)["tension"].ratio
    assert wet > whole


def test_reversed_moment_needs_both_edges_braced():
    beam = Member(
        section=RectangularSection(60, 200), material=structural_class("C24"), length=4000
    )
    reversed_ = {DEAD: Forces(Mx=0.5e6), WIND: Forces(Mx=-2e6)}
    assert _says(check_actions(beam, reversed_, 1, unbraced_length=1000), "both edges")
    assert not _says(check_actions(beam, reversed_, 1), "both edges")
    same = {DEAD: Forces(Mx=0.5e6), WIND: Forces(Mx=2e6)}
    assert not _says(check_actions(beam, same, 1, unbraced_length=1000), "both edges")
    about_y = {DEAD: Forces(My=0.2e6), WIND: Forces(My=-1e6)}
    assert not _says(check_actions(beam, about_y, 1, unbraced_length=1000), "both edges")
    lying = Member(section=RectangularSection(200, 60), material=beam.material, length=4000)
    assert _says(check_actions(lying, about_y, 1, unbraced_length=1000), "both edges")


def test_what_is_left_out_is_reported(column):
    pushed = check_actions(column, {DEAD: Forces(N=20e3), WIND: Forces(N=-20e3)}, 1)
    for item in (
        "self-weight",
        "eccentricity",
        "bow above L/300",
        "bearing",
        "deflections",
        "fire",
    ):
        assert _says(pushed, item), item
    pulled = check_actions(column, {DEAD: Forces(N=20e3)}, 1)
    assert not _says(pulled, "eccentricity")
    log = Member(section=CircularSection(200), material=column.material, length=3000)
    bent = check_actions(log, {DEAD: Forces(N=-20e3, Mx=1e6)}, 1)
    assert _says(bent, "6.5.7")
    assert _says(bent, "eccentricity")
    # Only the combinations without wind compress this member.
    lifted = check_actions(column, {DEAD: Forces(N=-20e3), WIND: Forces(N=60e3)}, 1)
    assert _says(lifted, "eccentricity")


def test_wrong_inputs_are_rejected(column):
    with pytest.raises(TypeError, match="permanent or variable"):
        check_actions(column, {DEAD: Forces(N=1e3), ExceptionalAction("impact"): Forces(N=1e6)}, 1)
    with pytest.raises(TypeError, match="must be Forces"):
        check_actions(column, {DEAD: -30e3}, 1)
    with pytest.raises(ValueError, match="at least one action"):
        check_actions(column, {}, 1)
    twin = PermanentAction("dead", PermanentType.TIMBER_PRECAST_OR_INDUSTRIALISED)
    with pytest.raises(ValueError, match="repeated"):
        check_actions(column, {DEAD: Forces(N=1e3), twin: Forces(N=1e3)}, 1)
    for options in ({"net_area": 22_501}, {"net_area": 0}, {"unbraced_length": inf}):
        with pytest.raises(ValueError, match=next(iter(options))):
            check_actions(column, {DEAD: Forces(N=1e3)}, 1, **options)
    steel = Member(
        section=column.section,
        material=Material(name="steel", E=200_000, G=77_000, density=7850),
        length=3000,
    )
    with pytest.raises(TypeError, match="Timber"):
        check_actions(steel, {DEAD: Forces(N=1e3)}, 1)
