from math import inf, nan, pi

import pytest

from strasio.core import CircularSection, RectangularSection


def test_rectangle_of_example_8():
    section = RectangularSection(b=150, h=400)
    assert section.area == 60_000
    assert section.inertia_x == pytest.approx(8e8)
    assert section.inertia_y == pytest.approx(400 * 150**3 / 12)
    assert section.modulus_x == pytest.approx(4e6)
    assert section.modulus_y == pytest.approx(1.5e6)


def test_circle_of_example_14(examples):
    section = CircularSection(d=200)
    assert section.modulus_x == pytest.approx(examples["14"]["expected"]["W"], rel=1e-3)
    assert section.modulus_y == section.modulus_x
    assert section.area == pytest.approx(pi * 100**2)
    assert section.radius_x == pytest.approx(200 / 4)


def test_rotating_a_rectangle_swaps_the_axes():
    upright, flat = RectangularSection(60, 160), RectangularSection(160, 60)
    assert upright.modulus_x == pytest.approx(flat.modulus_y)
    assert upright.radius_y == pytest.approx(flat.radius_x)


@pytest.mark.parametrize("value", [0, -10, inf, nan])
def test_invalid_dimensions_are_rejected(value):
    with pytest.raises(ValueError, match="h must be a positive number"):
        RectangularSection(b=100, h=value)
    with pytest.raises(ValueError, match="d must be a positive number"):
        CircularSection(d=value)
