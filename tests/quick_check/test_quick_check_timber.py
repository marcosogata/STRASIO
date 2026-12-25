from dataclasses import replace
from math import inf, nan

import pytest

from strasio.codes.nbr7190 import clear_wood_class, structural_class
from strasio.codes.nbr7190.deflection import DeflectionLimits
from strasio.codes.nbr8681 import (
    ExceptionalAction,
    PermanentAction,
    PermanentType,
    VariableAction,
    VariableType,
)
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
        check_forces(beam, Forces(), "long", 1)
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


# Cases below come from errors that an independent review managed to hide from the first tests.


def _stresses(section, forces):
    return (
        abs(forces.N) / section.area,
        abs(forces.Mx) / section.modulus_x,
        abs(forces.My) / section.modulus_y,
    )


@pytest.mark.parametrize("moments", [(4e6, 0.3e6), (0.5e6, 2e6), (-4e6, 0.3e6)])
@pytest.mark.parametrize("axial", [0, 30e3, -30e3])
def test_both_equations_count_whichever_moment_dominates(moments, axial):
    section, timber = RectangularSection(100, 200), structural_class("C24")
    member = Member(section=section, material=timber, length=2500)
    forces = Forces(N=axial, Mx=moments[0], My=moments[1])
    report = check_forces(member, forces, "long", 1)
    n, x, y = _stresses(section, forces)
    fm, ft, fc = 12.0, 7.0, 10.5
    bend = max(x + 0.7 * y, 0.7 * x + y) / fm
    if axial == 0:
        assert report["bending"].ratio == pytest.approx(bend)
    elif axial > 0:
        assert report["bending and tension"].ratio == pytest.approx(n / ft + bend)
    else:
        assert report["bending and compression"].ratio == pytest.approx((n / fc) ** 2 + bend)


def test_buckling_counts_both_axes():
    timber = structural_class("C24")
    section = RectangularSection(100, 200)
    about_y = Member(section=section, material=timber, length=3000)
    about_x = Member(section=section, material=timber, length=6000, effective_length_y=500)
    forces = Forces(N=-20e3)
    slender_y = check_forces(about_y, forces, "long", 1)
    slender_x = check_forces(about_x, forces, "long", 1)
    assert slender_y["slenderness"].demand == pytest.approx(3000 * 12**0.5 / 100)
    assert slender_x["slenderness"].demand == pytest.approx(6000 * 12**0.5 / 200)
    # 6000 / 200 = 3000 / 100, so both have the same slenderness and the same ratio.
    assert slender_x["buckling"].ratio == pytest.approx(slender_y["buckling"].ratio)
    assert slender_x["maximum length"].demand == pytest.approx(30)
    assert slender_y["maximum length"].demand == pytest.approx(30)


def test_round_member_adds_both_moments_in_full():
    section = CircularSection(200)
    log = Member(section=section, material=structural_class("D30"), length=2000)
    report = check_forces(log, Forces(Mx=2e6, My=2e6), "long", 1)
    assert report["bending"].ratio == pytest.approx(2 * 2e6 / section.modulus_x / 15)


def test_length_limits_of_round_members():
    log = Member(section=CircularSection(100), material=structural_class("D30"), length=5100)
    assert not check_forces(log, Forces(N=1e3), "long", 1)["maximum length"].passes
    names = {check.name for check in check_forces(log, Forces(N=-1e3), "long", 1).checks}
    assert "maximum length" not in names
    assert "slenderness" in names


@pytest.mark.parametrize("forces", [Forces(Vx=-9e3), Forces(Vy=-9e3), Forces(Vx=9e3, Vy=1e3)])
def test_shear_in_either_direction(beam, forces):
    tau = 1.5 * 9e3 / 16_000
    assert check_forces(beam, forces, "long", 1)["shear"].ratio == pytest.approx(tau / (2.8 / 1.8))


def test_thickness_is_the_smaller_side():
    plank = Member(
        section=RectangularSection(300, 40), material=structural_class("C24"), length=1000
    )
    report = check_forces(plank, Forces(Mx=1e4), "long", 1)
    assert report["minimum thickness"].capacity == 40
    assert not report.passes


def test_lateral_stability_uses_the_plane_of_each_moment():
    timber = structural_class("C24")
    upright = Member(section=RectangularSection(50, 400), material=timber, length=6000)
    lying = Member(section=RectangularSection(400, 50), material=timber, length=6000)
    expected = check_forces(upright, Forces(Mx=12e6), "long", 1)["lateral stability"].ratio
    assert expected > 1
    turned = check_forces(lying, Forces(My=12e6), "long", 1)
    assert turned["lateral stability"].ratio == pytest.approx(expected)
    square = Member(section=RectangularSection(200, 200), material=timber, length=6000)
    both = check_forces(square, Forces(Mx=1e6, My=9e6), "long", 1)
    alone = check_forces(square, Forces(My=9e6), "long", 1)
    assert both["lateral stability"].ratio == pytest.approx(alone["lateral stability"].ratio)


def test_axial_compression_adds_to_the_stress_in_lateral_stability():
    member = Member(
        section=RectangularSection(50, 400), material=structural_class("C24"), length=6000
    )
    alone = check_forces(member, Forces(Mx=8e6), "long", 1)["lateral stability"].ratio
    loaded = check_forces(member, Forces(N=-30e3, Mx=8e6), "long", 1)["lateral stability"].ratio
    pulled = check_forces(member, Forces(N=30e3, Mx=8e6), "long", 1)["lateral stability"].ratio
    assert loaded / alone == pytest.approx((6 + 1.5) / 6)
    assert pulled == pytest.approx(alone)


def test_net_area_counts_in_compression():
    strut = Member(
        section=RectangularSection(100, 200), material=structural_class("C24"), length=300
    )
    report = check_forces(strut, Forces(N=-160e3), "long", 2, net_area=12_000)
    assert report["compression"].ratio == pytest.approx(160 / 12 / (0.63 * 21 / 1.4))
    slender = replace(strut, length=3000)
    gross = check_forces(slender, Forces(N=-20e3), "long", 2)["buckling"].ratio
    net = check_forces(slender, Forces(N=-20e3), "long", 2, net_area=10_000)["buckling"].ratio
    assert net == pytest.approx(2 * gross)


def test_uplift_compresses_the_unbraced_bottom_edge():
    beam = Member(
        section=RectangularSection(60, 350), material=structural_class("C24"), length=6000
    )
    loads = {DEAD: 0.3, WIND: -1.5}
    report = check_beam(beam, loads, 1, unbraced_length=600)
    assert not report["lateral stability"].passes
    assert "wind" in report["lateral stability"].combination
    assert any("uplift" in item for item in report.not_checked)
    braced = check_beam(beam, loads, 1, unbraced_length=600, unbraced_length_uplift=600)
    assert braced["lateral stability"].passes
    gravity = check_beam(beam, {DEAD: 1.5}, 1, unbraced_length_uplift=600)
    assert gravity["lateral stability"] == check_beam(beam, {DEAD: 1.5}, 1)["lateral stability"]
    assert not any("uplift" in item for item in gravity.not_checked)


def test_a_load_is_never_dropped(beam):
    own = PermanentAction("self-weight", PermanentType.TIMBER_PRECAST_OR_INDUSTRIALISED)
    with pytest.raises(ValueError, match="self-weight"):
        check_beam(beam, {own: 5.0}, 1)
    assert not check_beam(beam, {own: 5.0}, 1, include_self_weight=False).passes
    with pytest.raises(TypeError, match="permanent or variable"):
        check_beam(beam, {DEAD: 0.5, ExceptionalAction("impact"): 50.0}, 1)


def test_loads_that_cancel_out_are_rejected(beam):
    other = PermanentAction("other", PermanentType.GENERAL_CONSTRUCTION)
    with pytest.raises(ValueError, match="cancel"):
        check_beam(
            beam, {DEAD: 1.0, other: -1.0}, 1, include_self_weight=False, grouped_permanent=True
        )


def test_options_reach_the_checks(beam):
    thin = Member(section=RectangularSection(40, 200), material=beam.material, length=3000)
    assert not check_beam(thin, {DEAD: 0.2}, 1)["minimum thickness"].passes
    assert check_beam(thin, {DEAD: 0.2}, 1, secondary=True)["minimum thickness"].passes
    one = check_beam(thin, {DEAD: 0.2}, 1, unbraced_length=1000)["lateral stability"].ratio
    half = check_beam(thin, {DEAD: 0.2}, 1, unbraced_length=500)["lateral stability"].ratio
    assert half == pytest.approx(one / 2)


def test_camber_limit_uses_only_the_permanent_deflection(beam):
    options = {"include_self_weight": False}
    permanent = check_beam(beam, {DEAD: 1.0}, 1, **options)["instantaneous deflection"].demand
    loads = {DEAD: 1.0, LIVE: 2.0}
    check_beam(beam, loads, 1, camber=0.66 * permanent, **options)
    with pytest.raises(ValueError, match="camber"):
        check_beam(beam, loads, 1, camber=0.68 * permanent, **options)


def test_camber_works_against_uplift(beam):
    loads = {DEAD: 1.0, WIND: -9.0}
    report = check_beam(beam, {DEAD: 1.0}, 1, camber=2)
    assert report["net final deflection"].demand < report["final deflection"].demand
    lifted = check_beam(beam, {**loads, LIVE: 0.0}, 1)
    assert lifted["instantaneous deflection"].demand > 0


def test_a_beam_reports_everything_it_leaves_out(beam):
    report = check_beam(beam, {DEAD: 1.0, LIVE: 0.5}, 1)
    for item in ("bearing", "rotation", "brittle", "vibration", "connections", "holes", "fire"):
        assert any(item in left_out for left_out in report.not_checked), item
    assert not any("deflections" in item for item in report.not_checked)
    full = check_beam(beam, {DEAD: 1.0, LIVE: 0.5}, 1, brittle_finishes=True, bearing_length=80)
    assert not any("brittle" in item or "bearing" in item for item in full.not_checked)
    log = Member(section=CircularSection(200), material=beam.material, length=3000)
    assert any("6.5.7" in item for item in check_beam(log, {DEAD: 1.0}, 1).not_checked)


def test_given_forces_report_everything_they_leave_out(beam):
    column = check_forces(beam, Forces(N=-1e3), "long", 1)
    for item in ("eccentricity", "bow above L/300", "bearing", "deflections"):
        assert any(item in left_out for left_out in column.not_checked), item
    tie = check_forces(beam, Forces(N=1e3), "long", 1)
    assert not any("eccentricity" in item or "bow" in item for item in tie.not_checked)
    bent = check_forces(beam, Forces(Mx=1e5), "long", 1)
    assert any("rotation" in item for item in bent.not_checked)


def test_bearing_length_must_fit_in_the_beam(beam):
    with pytest.raises(ValueError, match="bearing_length"):
        check_beam(beam, {DEAD: 1.0}, 1, bearing_length=2001)


def test_default_unbraced_length_is_the_member_length_not_the_buckling_length():
    member = Member(
        section=RectangularSection(50, 200),
        material=structural_class("C24"),
        length=3000,
        effective_length_x=500,
        effective_length_y=500,
    )
    default = check_forces(member, Forces(Mx=1e6), "long", 1)
    whole = check_forces(member, Forces(Mx=1e6), "long", 1, unbraced_length=3000)
    assert default["lateral stability"] == whole["lateral stability"]
    for load in (0.3, -0.3):
        options = {"include_self_weight": False}
        default = check_beam(member, {DEAD: load}, 1, **options)
        whole = check_beam(
            member, {DEAD: load}, 1, unbraced_length=3000, unbraced_length_uplift=3000, **options
        )
        assert default["lateral stability"] == whole["lateral stability"]


def test_lateral_stability_takes_the_axial_stress_on_the_net_area():
    member = Member(
        section=RectangularSection(50, 400), material=structural_class("C24"), length=6000
    )
    alone = check_forces(member, Forces(Mx=8e6), "long", 1)["lateral stability"].ratio
    loaded = check_forces(member, Forces(N=-30e3, Mx=8e6), "long", 1, net_area=10_000)
    assert loaded["lateral stability"].ratio / alone == pytest.approx((6 + 3) / 6)


@pytest.mark.parametrize("moments", [(2e5, 1e6), (1e6, 2e5)])
def test_slender_square_member_keeps_the_worst_plane(moments):
    pole = Member(
        section=RectangularSection(60, 60), material=structural_class("C24"), length=20_000
    )
    both = check_forces(pole, Forces(Mx=moments[0], My=moments[1]), "long", 1)
    worst = check_forces(pole, Forces(Mx=1e6), "long", 1)
    assert both["lateral stability"].ratio == pytest.approx(worst["lateral stability"].ratio)


def test_bending_about_the_weak_axis_needs_no_lateral_stability_check():
    plank = Member(
        section=RectangularSection(300, 50), material=structural_class("C24"), length=2000
    )
    for report in (
        check_forces(plank, Forces(Mx=1e5), "long", 1),
        check_beam(plank, {DEAD: 0.2}, 1),
    ):
        assert "lateral stability" not in {check.name for check in report.checks}
        assert not any("6.5.6" in item for item in report.not_checked)
    # About the strong axis the same plank still needs the check, alone or not.
    for forces in (Forces(My=1e5), Forces(Mx=1e5, My=1e5)):
        checks = check_forces(plank, forces, "long", 1).checks
        assert "lateral stability" in {check.name for check in checks}


def test_uplift_does_not_hide_the_other_omissions():
    log = Member(section=CircularSection(200), material=structural_class("C24"), length=3000)
    report = check_beam(log, {WIND: -2.0}, 1, include_self_weight=False)
    assert any("6.5.7" in left_out for left_out in report.not_checked)
    assert any("uplift" in left_out for left_out in report.not_checked)


def test_bearing_is_reported_as_left_out_when_only_uplift_acts(beam):
    report = check_beam(beam, {WIND: -2.0}, 1, include_self_weight=False, bearing_length=80)
    assert any("bearing" in item for item in report.not_checked)


@pytest.mark.parametrize("forces", [Forces(Vx=1e3, T=1e4), Forces(Vy=1e3, T=1e4)])
def test_torsion_with_shear_is_reported(beam, forces):
    report = check_forces(beam, forces, "long", 1)
    assert any("acting together" in item for item in report.not_checked)


def test_camber_adds_to_a_final_deflection_that_is_upward(beam):
    loads = {DEAD: 1.0, LIVE: -9.0}
    report = check_beam(beam, loads, 1, include_self_weight=False, camber=1)
    assert report["net final deflection"].demand == pytest.approx(
        report["final deflection"].demand + 1
    )


def test_camber_needs_a_downward_permanent_deflection(beam):
    with pytest.raises(ValueError, match="camber"):
        check_beam(beam, {DEAD: -1.0, LIVE: 3.0}, 1, include_self_weight=False, camber=1)


@pytest.mark.parametrize("value", [0, -1, nan, inf])
def test_invalid_lengths_and_areas_are_rejected(beam, value):
    with pytest.raises(ValueError, match="net_area"):
        check_forces(beam, Forces(N=1e3), "long", 1, net_area=value)
    for name in ("unbraced_length", "unbraced_length_uplift", "bearing_length"):
        with pytest.raises(ValueError, match=name):
            check_beam(beam, {DEAD: 1.0}, 1, **{name: value})


def test_bearing_needs_a_rectangular_section():
    log = Member(section=CircularSection(200), material=structural_class("D30"), length=3000)
    with pytest.raises(ValueError, match="rectangular"):
        check_beam(log, {DEAD: 1.0}, 1, bearing_length=80)
