from math import pi

import pytest

from strasio.codes.nbr7190 import structural_class
from strasio.core import CircularSection, Member, RectangularSection
from strasio.core.beam import max_deflection, max_moment, max_shear, self_weight


@pytest.fixture
def beam_of_example_8(examples):
    given = examples["08"]["input"]
    return Member(
        section=RectangularSection(given["b"], given["h"]),
        material=structural_class(given["strength_class"]),
        length=given["L"],
    )


def test_example_8_effects(examples, beam_of_example_8):
    given, expected = examples["08"]["input"], examples["08"]["expected"]
    beam = beam_of_example_8
    q_k = given["dead_load_kg_per_m"] * given["g"] / 1000 + self_weight(beam)
    assert q_k == pytest.approx(expected["q_k"], rel=1e-3)
    q_d = given["gamma_g"] * q_k
    assert max_moment(q_d, beam.length) == pytest.approx(expected["M_d"] * 1e6, rel=1e-3)
    assert max_shear(q_d, beam.length) == pytest.approx(expected["V_d"] * 1e3, rel=1e-3)
    assert max_deflection(q_k, beam) == pytest.approx(expected["w_inst"], rel=1e-3)


def test_round_beam_deflection():
    beam = Member(section=CircularSection(200), material=structural_class("D30"), length=4000)
    bending = 5 * 2 * 4000**4 / (384 * 11_000 * pi * 200**4 / 64)
    shear = 10 / 9 * 2 * 4000**2 / (8 * 700 * pi * 100**2)
    assert max_deflection(2, beam) == pytest.approx(bending + shear)


def test_uplift_changes_the_sign(beam_of_example_8):
    beam = beam_of_example_8
    assert max_moment(-2, 5000) == -max_moment(2, 5000)
    assert max_shear(-2, 5000) == -max_shear(2, 5000)
    assert max_deflection(-2, beam) == -max_deflection(2, beam)
