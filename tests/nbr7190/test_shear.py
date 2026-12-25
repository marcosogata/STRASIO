from dataclasses import replace
from math import inf, nan, pi

import pytest

from strasio.codes.nbr7190 import clear_wood_class, design_values, structural_class
from strasio.codes.nbr7190.shear import (
    beam_shear_stress,
    notched_shear_stress,
    shear,
    shear_reduction,
    torsion_stress,
)
from strasio.core import CircularSection, RectangularSection


def test_example_8_shear(examples):
    expected = examples["08"]["expected"]
    tau = beam_shear_stress(expected["V_d"] * 1e3, RectangularSection(150, 400))
    assert tau == pytest.approx(expected["tau"], rel=1e-3)
    assert shear(tau, expected["fv0_d"]) == pytest.approx(expected["ratio_shear"], rel=1e-3)


def test_example_9_reduced_shear_and_notch(examples):
    given, expected = examples["09"]["input"], examples["09"]["expected"]
    values = design_values(
        structural_class(given["strength_class"]), given["load_duration"], given["moisture_class"]
    )
    V_d = given["P_d"] * (given["L"] - given["z"]) / given["L"]
    assert V_d == pytest.approx(expected["V_d"] * 1e3, rel=1e-3)

    V_red = V_d * shear_reduction(given["z"], given["h"])
    assert V_red == pytest.approx(expected["V_red"] * 1e3, rel=1e-3)
    tau = beam_shear_stress(V_red, RectangularSection(given["b"], given["h"]))
    assert shear(tau, values.fv_d) == pytest.approx(expected["ratio_red"], rel=1e-3)

    tau = notched_shear_stress(V_d, given["b"], given["h"], given["h1"])
    assert tau == pytest.approx(expected["tau_notch"], rel=1e-3)
    assert shear(tau, values.fv_d) == pytest.approx(expected["ratio_notch"], rel=1e-3)


def test_example_15_torsion(examples):
    given, expected = examples["15"]["input"], examples["15"]["expected"]
    section = RectangularSection(given["b"], given["h"])
    tau = torsion_stress(given["T_d"], section)
    assert tau == pytest.approx(expected["tau"], rel=1e-3)
    turned = RectangularSection(given["h"], given["b"])
    assert torsion_stress(given["T_d"], turned) == pytest.approx(tau)


@pytest.mark.parametrize(
    ("proportion", "coefficient"), [(1, 0.208), (1.5, 0.231), (2, 0.246), (3, 0.267), (10, 0.312)]
)
def test_torsion_coefficients_of_the_theory_of_elasticity(proportion, coefficient):
    section = RectangularSection(100, 100 * proportion)
    alpha = section.torsion_modulus / (100**2 * 100 * proportion)
    assert alpha == pytest.approx(coefficient, abs=1e-3)


def test_torsion_of_a_very_thin_plate():
    assert RectangularSection(1, 1e5).torsion_modulus == pytest.approx(1e5 / 3, rel=1e-3)


def test_round_section():
    section = CircularSection(200)
    assert beam_shear_stress(9000, section) == pytest.approx(4 / 3 * 9000 / (pi * 100**2))
    assert torsion_stress(1e6, section) == pytest.approx(16 * 1e6 / (pi * 200**3))


def test_shear_reduction_limits():
    assert shear_reduction(0, 200) == 0
    assert shear_reduction(200, 200) == 0.5
    assert shear_reduction(400, 200) == 1
    assert shear_reduction(5000, 200) == 1


def test_notch_limits():
    assert notched_shear_stress(9000, 80, 200, 200) == pytest.approx(1.5 * 9000 / (80 * 200))
    assert notched_shear_stress(9000, 80, 200, 150.1) > 0
    with pytest.raises(ValueError, match="0.75 h"):
        notched_shear_stress(9000, 80, 200, 150)
    with pytest.raises(ValueError, match="h1"):
        notched_shear_stress(9000, 80, 200, 201)


def test_shear_strength_from_compression_only_when_unknown():
    softwood = structural_class("C24")
    unknown = design_values(replace(softwood, fv_k=None), "long", 1)
    assert unknown.fv_d == pytest.approx(0.12 * 0.7 * 21 / 1.4)
    assert design_values(softwood, "long", 1).fv_d == pytest.approx(0.7 * 4 / 1.8)
    by_name = replace(softwood, fv_k=None, wood_type="softwood")
    assert design_values(by_name, "long", 1).fv_d == unknown.fv_d
    hardwood = replace(clear_wood_class("D40"), fv_k=None)
    assert design_values(hardwood, "long", 1).fv_d == pytest.approx(0.10 * 0.7 * 40 / 1.4)


@pytest.mark.parametrize("bad", [-1, nan, inf])
def test_invalid_input_is_rejected(bad):
    section = RectangularSection(80, 200)
    calls = [
        lambda: beam_shear_stress(bad, section),
        lambda: notched_shear_stress(bad, 80, 200, 160),
        lambda: notched_shear_stress(1, bad, 200, 160),
        lambda: notched_shear_stress(1, 80, bad, 160),
        lambda: notched_shear_stress(1, 80, 200, bad),
        lambda: shear_reduction(bad, 200),
        lambda: shear_reduction(1, bad),
        lambda: torsion_stress(bad, section),
        lambda: shear(bad, 1),
        lambda: shear(1, bad),
    ]
    for call in calls:
        with pytest.raises(ValueError, match="number"):
            call()
