from dataclasses import replace
from math import inf, nan

import pytest

from strasio.codes.nbr7190 import clear_wood_class, structural_class
from strasio.codes.nbr7190.deflection import DeflectionLimits
from strasio.codes.nbr8681 import PermanentAction, PermanentType, VariableAction, VariableType
from strasio.core import CircularSection, LoadDuration, Material, Member, RectangularSection
from strasio.quick_check import Forces, check_beam, check_forces

DEAD = PermanentAction("dead", PermanentType.GENERAL_CONSTRUCTION)
LIVE = VariableAction("live", VariableType.RESIDENTIAL, LoadDuration.LONG)
WIND = VariableAction("wind", VariableType.WIND, LoadDuration.INSTANTANEOUS)


def _member(given, **lengths):
    return Member(
        section=RectangularSection(given["b"], given["h"]),
        material=structural_class(given["strength_class"]),
        **lengths,
    )


def _check(example, forces, **options):
    given = example["input"]
    member = _member(given, **options.pop("lengths", {"length": 1500}))
    return check_forces(member, forces, given["load_duration"], given["moisture_class"], **options)


@pytest.fixture
def beam():
    return Member(
        section=RectangularSection(80, 200), material=structural_class("C24"), length=4000
    )


def test_example_8_beam(examples):
    given, expected = examples["08"]["input"], examples["08"]["expected"]
    load = given["dead_load_kg_per_m"] * given["g"] / 1000
    report = check_beam(
        _member(given, length=given["L"]),
        {DEAD: load},
        given["moisture_class"],
        grouped_permanent=True,
    )
    assert report["bending"].ratio == pytest.approx(expected["ratio_bending"], rel=1e-3)
    assert report["shear"].ratio == pytest.approx(expected["ratio_shear"], rel=1e-3)
    assert report["lateral stability"].ratio == pytest.approx(
        expected["L1_over_b"] / expected["L1_over_b_max"], rel=1e-3
    )
    assert report["instantaneous deflection"].demand == pytest.approx(expected["w_inst"], rel=1e-3)
    assert report["instantaneous deflection"].capacity == pytest.approx(expected["w_inst_lim"])
    assert report["final deflection"].demand == pytest.approx(expected["w_fin"], rel=1e-3)
    assert report["final deflection"].capacity == pytest.approx(expected["w_fin_lim"], rel=1e-3)
    assert report["net final deflection"].capacity == pytest.approx(given["L"] / 350)
    assert report.governing.name == "net final deflection"
    assert report.passes


def test_example_12_is_rejected_by_buckling_only(examples):
    given, expected = examples["12"]["input"], examples["12"]["expected"]
    report = _check(
        examples["12"],
        Forces(N=-given["N_d"], Mx=given["Mx_d"], My=given["My_d"]),
        lengths={"length": given["L0x"]},
    )
    assert report["bending and compression"].ratio == pytest.approx(
        expected["strength_1"], rel=1e-3
    )
    assert report.governing.name == "buckling"
    assert report.governing.ratio == pytest.approx(expected["stability_y"], rel=1e-3)
    assert not report.passes
    assert [check.name for check in report.checks if not check.passes] == ["buckling"]


def test_other_examples_with_given_forces(examples):
    given, expected = examples["05"]["input"], examples["05"]["expected"]
    report = _check(examples["05"], Forces(N=given["N_d"]), net_area=expected["A_net"])
    assert report["tension"].ratio == pytest.approx(expected["ratio"], rel=1e-3)
    assert report["maximum length"].ratio == pytest.approx(given["L0"] / expected["L0_max"])

    given, expected = examples["10"]["input"], examples["10"]["expected"]
    report = _check(examples["10"], Forces(Mx=-given["Mx_d"], My=given["My_d"]))
    assert report["bending"].ratio == pytest.approx(expected["ratio_1"], rel=1e-3)

    given, expected = examples["11"]["input"], examples["11"]["expected"]
    report = _check(examples["11"], Forces(N=-given["N_d"]), lengths={"length": given["L0"]})
    assert report["compression"].ratio == pytest.approx(expected["ratio_strength"], rel=1e-3)
    assert report["buckling"].ratio == pytest.approx(expected["ratio_stability"], rel=1e-3)
    assert report["slenderness"].demand == pytest.approx(expected["slenderness"], rel=1e-3)

    given, expected = examples["13"]["input"], examples["13"]["expected"]
    report = _check(examples["13"], Forces(N=given["N_d"], Mx=given["Mx_d"], My=given["My_d"]))
    assert report["bending and tension"].ratio == pytest.approx(expected["ratio_1"], rel=1e-3)

    given, expected = examples["15"]["input"], examples["15"]["expected"]
    report = _check(examples["15"], Forces(T=-given["T_d"]))
    assert report["torsion"].ratio == pytest.approx(expected["ratio"], rel=1e-3)


def test_example_16_dimensions_and_slenderness(examples):
    given = examples["16"]["input"]
    timber = structural_class("C24")
    small = Member(
        section=RectangularSection(given["b_small"], given["h_small"]), material=timber, length=900
    )
    report = check_forces(small, Forces(Mx=1000), "long", 1)
    assert not report["minimum area"].passes
    assert not report["minimum thickness"].passes
    assert check_forces(small, Forces(Mx=1000), "long", 1, secondary=True).passes

    slender = Member(
        section=RectangularSection(given["b"], given["h"]), material=timber, length=given["L0"]
    )
    report = check_forces(slender, Forces(N=-1000), "long", 1)
    assert not report["slenderness"].passes
    assert not report["maximum length"].passes
    assert check_forces(slender, Forces(N=1000), "long", 1)["maximum length"].passes


def test_beam_with_dead_and_live_load_by_hand(beam):
    """C24, moisture class 1, dead 0.5 and live 1.0 kN/m, without self-weight."""
    report = check_beam(beam, {DEAD: 0.5, LIVE: 1.0}, 1, include_self_weight=False)
    w = 80 * 200**2 / 6
    sigma = (1.5 * 0.5 + 1.5 * 1.0) * 4000**2 / 8 / w
    assert report["bending"].ratio == pytest.approx(sigma / (0.7 * 24 / 1.4))
    assert report["bending"].combination == "1.50 dead + 1.50 live"
    tau = 1.5 * 2.25 * 4000 / 2 / (80 * 200)
    assert report["shear"].ratio == pytest.approx(tau / (0.7 * 4 / 1.8))

    inertia = 80 * 200**3 / 12
    per_load = 5 * 4000**4 / (384 * 11_000 * inertia) + 1.2 * 4000**2 / (8 * 700 * 16_000)
    assert report["instantaneous deflection"].demand == pytest.approx(1.5 * per_load)
    assert report["final deflection"].demand == pytest.approx((0.5 + 0.3) * per_load * 1.6)


def test_each_combination_uses_its_own_kmod(beam):
    """The dead load alone governs over dead plus a small live load."""
    report = check_beam(beam, {DEAD: 2.0, LIVE: 0.1}, 1, include_self_weight=False)
    assert report["bending"].combination == "1.50 dead"
    assert report["bending"].capacity == pytest.approx(0.6 * 24 / 1.4)


def test_uplift_governs_a_light_roof(beam):
    report = check_beam(beam, {DEAD: 0.2, WIND: -3.0}, 1, bearing_length=80)
    assert report["bending"].combination == "1.00 dead + 1.00 self-weight + 1.40 wind"
    assert "wind" not in report["bearing"].combination
    deflection = report["instantaneous deflection"]
    assert "wind" in deflection.combination
    assert deflection.demand > 0


def test_self_weight_is_included_by_default(beam):
    with_it = check_beam(beam, {DEAD: 1.0}, 1)
    without = check_beam(beam, {DEAD: 1.0}, 1, include_self_weight=False)
    weight = 420 * 0.08 * 0.2 * 9.81 / 1000
    assert with_it["shear"].ratio / without["shear"].ratio == pytest.approx(
        (1.5 + 1.3 * weight) / 1.5
    )


def test_bearing(beam):
    report = check_beam(beam, {DEAD: 2.0}, 1, include_self_weight=False, bearing_length=100)
    sigma = 1.5 * 2.0 * 4000 / 2 / (80 * 100)
    assert report["bearing"].ratio == pytest.approx(sigma / (0.6 * 2.5 / 1.4))
    assert "bearing on the supports" not in report.not_checked
    assert "bearing on the supports" in check_beam(beam, {DEAD: 2.0}, 1).not_checked


def test_camber_reduces_only_the_net_final_deflection(beam):
    plain = check_beam(beam, {DEAD: 1.0}, 1)
    cambered = check_beam(beam, {DEAD: 1.0}, 1, camber=3)
    assert cambered["net final deflection"].demand == pytest.approx(
        plain["net final deflection"].demand - 3
    )
    assert cambered["final deflection"] == plain["final deflection"]
    with pytest.raises(ValueError, match="camber"):
        check_beam(beam, {DEAD: 1.0}, 1, camber=20)
    with pytest.raises(ValueError, match="camber"):
        check_beam(beam, {DEAD: 1.0}, 1, camber=-1)


def test_brittle_finishes_use_only_the_variable_actions(beam):
    report = check_beam(
        beam, {DEAD: 1.0, LIVE: 0.5}, 1, include_self_weight=False, brittle_finishes=True
    )
    total = report["instantaneous deflection"].demand
    partial = report["deflection from variable actions"]
    assert partial.demand == pytest.approx(total / 3)
    assert partial.capacity == 8


def test_other_deflection_limits(beam):
    limits = DeflectionLimits(instantaneous=300, final=150, net_final=250)
    report = check_beam(beam, {DEAD: 1.0}, 1, limits=limits)
    assert report["instantaneous deflection"].capacity == pytest.approx(4000 / 300)
    assert report["final deflection"].capacity == pytest.approx(4000 / 150)
    assert report["net final deflection"].capacity == pytest.approx(16)


def test_lateral_supports_reduce_the_unbraced_length():
    slender = Member(
        section=RectangularSection(50, 400), material=structural_class("C24"), length=6000
    )
    forces = Forces(Mx=12e6)
    free = check_forces(slender, forces, "long", 1)["lateral stability"]
    braced = check_forces(slender, forces, "long", 1, unbraced_length=1000)["lateral stability"]
    assert not free.passes
    assert braced.passes


def test_what_is_left_out_is_reported():
    timber = structural_class("C24")
    log = Member(section=CircularSection(200), material=timber, length=4000)
    report = check_forces(log, Forces(Mx=1e6, Vx=10, Vy=10), "long", 1)
    assert any("6.5.7" in item for item in report.not_checked)
    assert any("two directions" in item for item in report.not_checked)
    plank = Member(section=RectangularSection(300, 50), material=timber, length=2000)
    report = check_forces(plank, Forces(Mx=1e5), "long", 1)
    assert any("weak axis" in item for item in report.not_checked)
    for item in ("connections", "grain", "notches", "fire"):
        assert any(item in left_out for left_out in report.not_checked)


def test_native_timber_of_table_2(beam):
    native = replace(beam, material=clear_wood_class("D40"))
    report = check_beam(native, {DEAD: 1.0}, 2, bearing_length=80)
    assert report["bearing"].capacity == pytest.approx(0.25 * 0.54 * 40 / 1.4)


def test_invalid_input_is_rejected(beam):
    steel = Material(name="steel", E=200_000, G=77_000, density=7850)
    with pytest.raises(TypeError, match="Timber"):
        check_beam(replace(beam, material=steel), {DEAD: 1.0}, 1)
    with pytest.raises(TypeError, match="Timber"):
        check_forces(replace(beam, material=steel), Forces(N=1), "long", 1)
    with pytest.raises(ValueError, match="at least one force"):
        Forces()
    with pytest.raises(ValueError, match="at least one load"):
        check_beam(beam, {}, 1, include_self_weight=False)
    for bad in (nan, inf):
        with pytest.raises(ValueError, match="Mx"):
            Forces(Mx=bad)
        with pytest.raises(ValueError, match="dead"):
            check_beam(beam, {DEAD: bad}, 1)
    with pytest.raises(ValueError, match="net_area"):
        check_forces(beam, Forces(N=1), "long", 1, net_area=20_000)
    with pytest.raises(ValueError, match="unbraced_length"):
        check_forces(beam, Forces(Mx=1), "long", 1, unbraced_length=0)
    with pytest.raises(ValueError, match="bearing_length"):
        check_beam(beam, {DEAD: 1.0}, 1, bearing_length=0)
