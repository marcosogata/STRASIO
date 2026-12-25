from math import nan

import pytest

from strasio.codes.nbr7190 import design_values, structural_class
from strasio.codes.nbr7190.normal_stress import (
    bending,
    bending_and_compression,
    bending_and_tension,
    bending_reduction,
    compression,
    tension,
    theoretical_span,
)
from strasio.core import CircularSection, RectangularSection


def _setup(example):
    given = example["input"]
    values = design_values(
        structural_class(given["strength_class"]), given["load_duration"], given["moisture_class"]
    )
    return given, example["expected"], values, RectangularSection(given["b"], given["h"])


def test_example_5_tension_with_holes(examples):
    given, expected, values, section = _setup(examples["05"])
    net_area = section.area - given["holes"] * given["hole_diameter"] * given["b"]
    assert net_area == pytest.approx(expected["A_net"], rel=1e-3)
    ratio = tension(given["N_d"] / net_area, values.ft0_d)
    assert ratio == pytest.approx(expected["ratio"], rel=1e-3)


def test_example_8_bending(examples):
    _, expected, values, section = _setup(examples["08"])
    sigma = expected["M_d"] * 1e6 / section.modulus_x
    assert sigma == pytest.approx(expected["sigma_m"], rel=1e-3)
    ratio = max(bending(sigma, 0, values.fm_d, bending_reduction(section)))
    assert ratio == pytest.approx(expected["ratio_bending"], rel=1e-3)


def test_example_10_biaxial_bending(examples):
    given, expected, values, section = _setup(examples["10"])
    ratios = bending(
        given["Mx_d"] / section.modulus_x,
        given["My_d"] / section.modulus_y,
        values.fm_d,
        bending_reduction(section),
    )
    assert ratios == pytest.approx((expected["ratio_1"], expected["ratio_2"]), rel=1e-3)


def test_example_11_compression(examples):
    given, expected, values, section = _setup(examples["11"])
    ratio = compression(given["N_d"] / section.area, values.fc0_d)
    assert ratio == pytest.approx(expected["ratio_strength"], rel=1e-3)


def test_example_12_bending_and_compression(examples):
    given, expected, values, section = _setup(examples["12"])
    ratios = bending_and_compression(
        given["N_d"] / section.area,
        given["Mx_d"] / section.modulus_x,
        given["My_d"] / section.modulus_y,
        values.fc0_d,
        values.fm_d,
        bending_reduction(section),
    )
    assert ratios == pytest.approx((expected["strength_1"], expected["strength_2"]), rel=1e-3)


def test_example_13_bending_and_tension(examples):
    given, expected, values, section = _setup(examples["13"])
    ratios = bending_and_tension(
        given["N_d"] / section.area,
        given["Mx_d"] / section.modulus_x,
        given["My_d"] / section.modulus_y,
        values.ft0_d,
        values.fm_d,
        bending_reduction(section),
    )
    assert ratios == pytest.approx((expected["ratio_1"], expected["ratio_2"]), rel=1e-3)


def test_bending_reduction_is_only_for_rectangles():
    assert bending_reduction(RectangularSection(100, 200)) == 0.7
    assert bending_reduction(CircularSection(200)) == 1.0


def test_theoretical_span():
    assert theoretical_span(4200, 4000, 80) == 4080
    assert theoretical_span(4200, 4000, 400) == 4100
    assert theoretical_span(4050, 4000, 400) == 4050
    assert theoretical_span(4000, 4000, 400) == 4000


@pytest.mark.parametrize("arguments", [(4000, 4200, 200), (0, 4000, 200), (4200, 0, 200)])
def test_invalid_spans_are_rejected(arguments):
    with pytest.raises(ValueError, match="span|support"):
        theoretical_span(*arguments)
    with pytest.raises(ValueError, match="height"):
        theoretical_span(4200, 4000, 0)


@pytest.mark.parametrize("k_m", [0.07, 0, -0.7, 7, nan])
def test_only_the_factors_of_the_standard_are_accepted(k_m):
    with pytest.raises(ValueError, match="k_m"):
        bending(1, 1, 10, k_m)


@pytest.mark.parametrize("bad", [-1, nan])
def test_signed_stresses_are_rejected(bad):
    calls = [
        lambda: tension(bad, 10),
        lambda: compression(bad, 10),
        lambda: bending(bad, 0, 10, 0.7),
        lambda: bending(0, bad, 10, 0.7),
        lambda: bending_and_tension(bad, 0, 0, 10, 10, 0.7),
        lambda: bending_and_compression(bad, 0, 0, 10, 10, 0.7),
    ]
    for call in calls:
        with pytest.raises(ValueError, match="absolute"):
            call()


@pytest.mark.parametrize("bad", [0, -1, nan])
def test_invalid_strengths_are_rejected(bad):
    calls = [
        lambda: tension(1, bad),
        lambda: compression(1, bad),
        lambda: bending(1, 1, bad, 0.7),
        lambda: bending_and_tension(1, 1, 1, bad, 10, 0.7),
        lambda: bending_and_compression(1, 1, 1, bad, 10, 0.7),
    ]
    for call in calls:
        with pytest.raises(ValueError, match="positive"):
            call()
