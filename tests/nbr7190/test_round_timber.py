import pytest

from strasio.codes.nbr7190 import design_values, structural_class
from strasio.codes.nbr7190.normal_stress import bending, bending_reduction
from strasio.codes.nbr7190.round_timber import equivalent_diameter
from strasio.core import CircularSection


def test_example_14(examples):
    given, expected = examples["14"]["input"], examples["14"]["expected"]
    section = CircularSection(equivalent_diameter(given["d_min"], given["d_max"]))
    assert section.d == pytest.approx(expected["d_eq"], rel=1e-3)
    sigma = given["M_d"] / section.modulus_x
    assert sigma == pytest.approx(expected["sigma"], rel=1e-3)
    values = design_values(
        structural_class(given["strength_class"]), given["load_duration"], given["moisture_class"]
    )
    ratio = max(bending(sigma, 0, values.fm_d, bending_reduction(section)))
    assert ratio == pytest.approx(expected["ratio"], rel=1e-3)


def test_limit_of_example_14(examples):
    expected = examples["14"]["expected"]["d_eq_capped"]
    assert equivalent_diameter(150, 400) == pytest.approx(expected, rel=1e-3)


def test_uniform_log_keeps_its_diameter():
    assert equivalent_diameter(200, 200) == 200


def test_swapped_ends_are_rejected():
    with pytest.raises(ValueError, match="d_max"):
        equivalent_diameter(240, 180)


@pytest.mark.parametrize("ends", [(0, 200), (-1, 200), (float("nan"), 200), (200, float("nan"))])
def test_invalid_diameters_are_rejected(ends):
    with pytest.raises(ValueError, match="positive"):
        equivalent_diameter(*ends)
