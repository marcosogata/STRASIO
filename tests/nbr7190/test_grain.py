from dataclasses import replace
from math import inf, nan

import pytest

from strasio.codes.nbr7190 import clear_wood_class, design_values, structural_class
from strasio.codes.nbr7190.grain import (
    bearing_factor,
    compression_perpendicular,
    strength_at_angle,
    tension_perpendicular,
)

FAR = 1000  # mm, away from the end of the member


def test_example_2_perpendicular_strengths(examples):
    given, expected = examples["02"]["input"], examples["02"]["expected"]
    timber = clear_wood_class(given["strength_class"])
    values = design_values(timber, given["load_duration"], given["moisture_class"])
    assert tension_perpendicular(values) == pytest.approx(expected["ft90_d"], rel=1e-3)
    assert compression_perpendicular(values) == pytest.approx(expected["fc90_d"], rel=1e-3)


def test_example_6_compression_at_an_angle(examples):
    given, expected = examples["06"]["input"], examples["06"]["expected"]
    timber = structural_class(given["strength_class"])
    values = design_values(timber, given["load_duration"], given["moisture_class"])
    fc90_d = compression_perpendicular(values)
    assert fc90_d == pytest.approx(expected["fc90_d"], rel=1e-3)
    strength = strength_at_angle(values.fc0_d, fc90_d, given["angle"])
    assert strength == pytest.approx(expected["fc_alpha_d"], rel=1e-3)


def test_example_7_bearing(examples):
    given, expected = examples["07"]["input"], examples["07"]["expected"]
    timber = structural_class(given["strength_class"])
    values = design_values(timber, given["load_duration"], given["moisture_class"])
    alpha_n = bearing_factor(given["bearing_length"], FAR)
    assert alpha_n == pytest.approx(expected["alpha_n"], rel=1e-3)
    sigma = given["N_d"] / (given["bearing_length"] * given["bearing_width"])
    assert sigma == pytest.approx(expected["sigma"], rel=1e-3)
    ratio = sigma / compression_perpendicular(values, alpha_n)
    assert ratio == pytest.approx(expected["ratio"], rel=1e-3)


@pytest.mark.parametrize(
    ("length", "expected"),
    [
        (10, 2.0),
        (20, 1.7),
        (30, 1.55),
        (40, 1.4),
        (50, 1.3),
        (75, 1.15),
        (100, 1.1),
        (150, 1.0),
        (5, 2.0),
        (15, 1.85),
        (62.5, 1.225),
        (400, 1.0),
    ],
)
def test_bearing_factor_table(length, expected):
    assert bearing_factor(length, FAR) == pytest.approx(expected)


def test_no_bearing_gain_near_the_end():
    assert bearing_factor(20, 74.9) == 1.0
    assert bearing_factor(20, 75) == pytest.approx(1.7)


def test_the_gain_applies_only_to_the_expression_from_parallel_strength():
    """Hardwood: 0.25 fc0,d governs without the gain, the table with a large one."""
    timber = structural_class("D40")
    values = design_values(timber, "long", 1)
    table = 0.7 * 8.3 / 1.4
    assert compression_perpendicular(values) == pytest.approx(0.25 * values.fc0_d)
    assert compression_perpendicular(values, 2.0) == pytest.approx(table)


def test_hankinson_limits():
    assert strength_at_angle(10, 1, 0) == 10
    assert strength_at_angle(10, 1, 6) == 10
    assert strength_at_angle(10, 1, 6.01) < 10
    assert strength_at_angle(10, 1, 90) == pytest.approx(1)


def test_equal_strengths_do_not_change_with_the_angle():
    assert strength_at_angle(10, 10, 45) == pytest.approx(10)


def test_tension_perpendicular_uses_the_smaller_value():
    timber = structural_class("C24")
    values = design_values(timber, "permanent", 2)
    assert tension_perpendicular(values) == pytest.approx(0.54 * 0.4 / 1.4)


def test_tension_perpendicular_from_parallel_strength_can_govern():
    timber = replace(structural_class("C24"), ft0_k=6, ft90_k=0.5)
    values = design_values(timber, "long", 1)
    assert tension_perpendicular(values) == pytest.approx(0.06 * 0.7 * 6 / 1.4)


@pytest.mark.parametrize("length", [0, -10, nan])
def test_invalid_bearing_length(length):
    with pytest.raises(ValueError, match="length"):
        bearing_factor(length, FAR)


@pytest.mark.parametrize("distance", [-1, nan, inf])
def test_invalid_end_distance(distance):
    with pytest.raises(ValueError, match="end_distance"):
        bearing_factor(20, distance)


def test_bearing_at_the_very_end_is_valid():
    assert bearing_factor(20, 0) == 1.0


@pytest.mark.parametrize("alpha_n", [170, 2.1, 0.9, -1, nan])
def test_a_length_is_not_accepted_as_alpha_n(alpha_n):
    timber = clear_wood_class("D40")
    with pytest.raises(ValueError, match="alpha_n"):
        compression_perpendicular(design_values(timber, "long", 2), alpha_n)


@pytest.mark.parametrize("angle", [-1, 91, nan])
def test_invalid_angle(angle):
    with pytest.raises(ValueError, match="angle"):
        strength_at_angle(10, 1, angle)


@pytest.mark.parametrize(("f0", "f90"), [(1, 10), (0, 0), (10, 0), (10, nan)])
def test_invalid_strengths(f0, f90):
    with pytest.raises(ValueError, match="f0|f90"):
        strength_at_angle(f0, f90, 80)
