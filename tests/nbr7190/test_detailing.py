from math import nan

import pytest

from strasio.codes.nbr7190.detailing import (
    MAX_LENGTH_COMPRESSION,
    MAX_LENGTH_TENSION,
    MinimumDimensions,
    length_ratio,
    minimum_dimensions,
)
from strasio.codes.nbr7190.stability import MAX_SLENDERNESS
from strasio.core import RectangularSection


def test_example_16(examples):
    given, expected = examples["16"]["input"], examples["16"]["expected"]
    small = RectangularSection(given["b_small"], given["h_small"])
    minimum = minimum_dimensions()
    assert small.area == pytest.approx(expected["area"] * 100)
    assert small.area < minimum.area
    assert small.width < minimum.thickness

    section = RectangularSection(given["b"], given["h"])
    slenderness = given["L0"] / section.radius_y
    assert slenderness == pytest.approx(expected["slenderness"], rel=1e-3)
    assert slenderness > MAX_SLENDERNESS
    assert section.b * MAX_LENGTH_COMPRESSION == expected["L0_max_compression"]
    assert section.b * MAX_LENGTH_TENSION == expected["L0_max_tension"]
    assert length_ratio(given["L0"], section.b) > MAX_LENGTH_COMPRESSION


def test_example_5_length_limit(examples):
    given, expected = examples["05"]["input"], examples["05"]["expected"]
    assert given["b"] * MAX_LENGTH_TENSION == expected["L0_max"]
    assert length_ratio(given["L0"], given["b"]) < MAX_LENGTH_TENSION


def test_minimum_dimensions():
    assert minimum_dimensions() == MinimumDimensions(5000, 50)
    assert minimum_dimensions(secondary=True) == MinimumDimensions(1800, 25)
    assert minimum_dimensions(multiple=True) == MinimumDimensions(3500, 25)
    assert minimum_dimensions(secondary=True, multiple=True) == MinimumDimensions(1800, 18)


@pytest.mark.parametrize("bad", [0, -1, nan])
def test_invalid_input_is_rejected(bad):
    with pytest.raises(ValueError, match="effective_length"):
        length_ratio(bad, 60)
    with pytest.raises(ValueError, match="side"):
        length_ratio(2500, bad)
