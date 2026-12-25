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
    assert tension_perpendicular(timber, values) == pytest.approx(expected["ft90_d"], rel=1e-3)
    assert compression_perpendicular(timber, values) == pytest.approx(expected["fc90_d"], rel=1e-3)


def test_example_6_compression_at_an_angle(examples):
    given, expected = examples["06"]["input"], examples["06"]["expected"]
    timber = structural_class(given["strength_class"])
    values = design_values(timber, given["load_duration"], given["moisture_class"])
    fc90_d = compression_perpendicular(timber, values)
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
    ratio = sigma / compression_perpendicular(timber, values, alpha_n)
    assert ratio == pytest.approx(expected["ratio"], rel=1e-3)


@pytest.mark.parametrize(
    ("length", "expected"),
    [(5, 2.0), (10, 2.0), (15, 1.85), (50, 1.3), (62.5, 1.225), (75, 1.15), (150, 1), (400, 1)],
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
    assert compression_perpendicular(timber, values) == pytest.approx(0.25 * values.fc0_d)
    assert compression_perpendicular(timber, values, 2.0) == pytest.approx(table)


def test_hankinson_limits():
    assert strength_at_angle(10, 1, 0) == 10
    assert strength_at_angle(10, 1, 6) == 10
    assert strength_at_angle(10, 1, 6.01) < 10
    assert strength_at_angle(10, 1, 90) == pytest.approx(1)


def test_tension_perpendicular_uses_the_smaller_value():
    timber = structural_class("C24")
    values = design_values(timber, "permanent", 2)
    assert tension_perpendicular(timber, values) == pytest.approx(0.54 * 0.4 / 1.4)


def test_invalid_input_is_rejected():
    with pytest.raises(ValueError):
        bearing_factor(0, FAR)
    with pytest.raises(ValueError):
        bearing_factor(50, -1)
    with pytest.raises(ValueError):
        strength_at_angle(10, 1, 91)
