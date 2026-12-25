from math import inf, nan, pi, sqrt

import pytest

from strasio.codes.nbr7190 import design_values, structural_class
from strasio.codes.nbr7190.stability import (
    MAX_SLENDERNESS,
    EndConditions,
    buckling_factor,
    column_stability,
    lateral_factor,
    lateral_stability,
    relative_slenderness,
)
from strasio.core import Member, RectangularSection


def _values(given):
    return design_values(
        structural_class(given["strength_class"]), given["load_duration"], given["moisture_class"]
    )


def test_example_11_column(examples):
    given, expected = examples["11"]["input"], examples["11"]["expected"]
    values = _values(given)
    column = Member(
        section=RectangularSection(given["b"], given["h"]),
        material=values.timber,
        length=given["L0"],
    )
    relative = relative_slenderness(column.slenderness_x, values.timber)
    assert relative == pytest.approx(expected["slenderness_rel"], rel=1e-3)
    assert buckling_factor(relative) == pytest.approx(expected["kc"], rel=1e-3)
    sigma = given["N_d"] / column.section.area
    ratios = column_stability(
        sigma, 0, 0, values, column.slenderness_x, column.slenderness_y, k_m=0.7
    )
    assert ratios == pytest.approx([expected["ratio_stability"]] * 2, rel=1e-3)


def test_example_12_fails_in_stability(examples):
    given, expected = examples["12"]["input"], examples["12"]["expected"]
    values = _values(given)
    section = RectangularSection(given["b"], given["h"])
    ratios = column_stability(
        given["N_d"] / section.area,
        given["Mx_d"] / section.modulus_x,
        given["My_d"] / section.modulus_y,
        values,
        given["L0x"] / section.radius_x,
        given["L0y"] / section.radius_y,
        k_m=0.7,
    )
    assert ratios == pytest.approx((expected["stability_x"], expected["stability_y"]), rel=1e-3)
    assert ratios[1] > 1


def test_buckling_factor_solves_the_perry_equation():
    """kc is the root of (1 - kc)(1 - kc r^2) = beta (r - 0.3) kc below 1 and 1 / r^2."""
    for relative in (0.31, 0.7, 1.0, 1.6, 2.4):
        for beta in (0.1, 0.2):
            kc = buckling_factor(relative, beta)
            assert (1 - kc) * (1 - kc * relative**2) == pytest.approx(
                beta * (relative - 0.3) * kc, abs=1e-12
            )
            assert 0 < kc < min(1, 1 / relative**2)


def test_stocky_column_needs_only_the_section_checks():
    values = design_values(structural_class("C24"), "long", 1)
    limit = 0.3 * pi / sqrt(21 / 7400)
    assert column_stability(1, 0, 0, values, 0.99 * limit, 0.99 * limit, 0.7) is None
    ratios = column_stability(1, 0, 0, values, 0.5 * limit, 1.5 * limit, 0.7)
    assert ratios[0] == pytest.approx(1 / values.fc0_d)
    assert ratios[1] > ratios[0]
    assert buckling_factor(0.3) == 1
    assert buckling_factor(0.1) == 1
    assert buckling_factor(0.3001) == pytest.approx(1, abs=1e-3)


def test_each_axis_uses_its_own_slenderness_and_bending():
    values = design_values(structural_class("C24"), "long", 1)
    slender_x = column_stability(2, 3, 1, values, 100, 50, 0.7)
    kc_x = buckling_factor(relative_slenderness(100, values.timber))
    kc_y = buckling_factor(relative_slenderness(50, values.timber))
    fc, fm = values.fc0_d, values.fm_d
    assert slender_x[0] == pytest.approx(2 / (kc_x * fc) + 3 / fm + 0.7 * 1 / fm)
    assert slender_x[1] == pytest.approx(2 / (kc_y * fc) + 0.7 * 3 / fm + 1 / fm)


def test_one_slender_axis_is_enough_to_require_the_check():
    values = design_values(structural_class("C24"), "permanent", 2)
    about_x = column_stability(8, 0, 0, values, 100, 15, 0.7)
    about_y = column_stability(8, 0, 0, values, 15, 100, 0.7)
    assert about_x is not None and about_y is not None
    assert max(about_x) == about_x[0] > 1
    assert about_y == pytest.approx(about_x[::-1])


def test_round_column_adds_both_moments_in_full():
    values = design_values(structural_class("C24"), "long", 1)
    kc = buckling_factor(relative_slenderness(60, values.timber))
    expected = 1 / (kc * values.fc0_d) + 6 / values.fm_d + 6 / values.fm_d
    assert column_stability(1, 6, 6, values, 60, 60, 1.0) == pytest.approx([expected] * 2)


@pytest.mark.parametrize("arguments", [(nan, 0, 0), (-1, 0, 0), (1, nan, 0), (1, 0, -1)])
def test_stocky_column_still_validates_its_input(arguments):
    values = design_values(structural_class("C24"), "long", 1)
    with pytest.raises(ValueError, match="absolute"):
        column_stability(*arguments, values, 10, 10, 0.7)


def test_table_7():
    assert MAX_SLENDERNESS == 140
    assert {end.name: end.value for end in EndConditions} == {
        "FIXED_FIXED": 0.65,
        "PINNED_FIXED": 0.80,
        "PINNED_PINNED": 1.00,
        "SWAY_FIXED_FIXED": 1.20,
        "FREE_FIXED": 2.10,
        "SWAY_FIXED_PINNED": 2.40,
    }
    assert EndConditions.FREE_FIXED.effective_length(3000) == pytest.approx(6300)


@pytest.mark.parametrize(
    ("proportion", "table_8"),
    [(1, 6), (2, 8.8), (3, 12.3), (5, 19.5), (8, 30.3), (10, 37.6), (15, 55.8), (20, 74)],
)
def test_lateral_factor_matches_table_8(proportion, table_8):
    assert lateral_factor(100, 100 * proportion) == pytest.approx(table_8, abs=0.08)


def test_example_8_lateral_stability(examples):
    given, expected = examples["08"]["input"], examples["08"]["expected"]
    values = _values(given)
    b, h, span = given["b"], given["h"], given["L"]
    assert lateral_factor(b, h) == pytest.approx(expected["beta_M"], rel=1e-3)
    ratio = lateral_stability(expected["sigma_m"], span, b, h, values)
    assert ratio == pytest.approx(expected["L1_over_b"] / expected["L1_over_b_max"], rel=1e-3)


def test_slender_beam_uses_the_stress_condition():
    values = design_values(structural_class("C24"), "long", 1)
    b, h, span = 50, 400, 6000
    allowed = values.E_ef / (span / b * lateral_factor(b, h))
    assert allowed < values.fm_d
    assert lateral_stability(allowed, span, b, h, values) == pytest.approx(1)
    assert lateral_stability(1.2 * allowed, span, b, h, values) == pytest.approx(1.2)


def test_the_length_condition_decides_only_when_it_is_met():
    values = design_values(structural_class("C24"), "long", 1)
    limit = 100 * values.E_ef / (lateral_factor(100, 300) * values.fm_d)
    low_stress = 0.5 * values.fm_d
    just_inside = lateral_stability(low_stress, 0.999 * limit, 100, 300, values)
    just_outside = lateral_stability(low_stress, 1.001 * limit, 100, 300, values)
    assert just_inside == pytest.approx(0.999)
    assert just_outside == pytest.approx(0.5 * 1.001)


@pytest.mark.parametrize("h", [100, 199])
def test_flat_beam_is_not_covered(h):
    with pytest.raises(ValueError, match="6.5.6 does not cover"):
        lateral_factor(200, h)


def test_zero_width_is_rejected():
    values = design_values(structural_class("C24"), "long", 1)
    with pytest.raises(ValueError, match="b must be"):
        lateral_stability(1, 5000, 0, 200, values)


@pytest.mark.parametrize("bad", [-1, nan, inf])
def test_invalid_input_is_rejected(bad):
    timber = structural_class("C24")
    values = design_values(timber, "long", 1)
    calls = [
        lambda: relative_slenderness(bad, timber),
        lambda: buckling_factor(bad),
        lambda: buckling_factor(1, bad),
        lambda: column_stability(1, 0, 0, values, bad, 50, 0.7),
        lambda: column_stability(1, 0, 0, values, 50, bad, 0.7),
        lambda: lateral_factor(bad, 100),
        lambda: lateral_factor(100, bad),
        lambda: lateral_stability(bad, 5000, 100, 200, values),
        lambda: lateral_stability(1, bad, 100, 200, values),
        lambda: EndConditions.FIXED_FIXED.effective_length(bad),
    ]
    for call in calls:
        with pytest.raises(ValueError, match="number"):
            call()
