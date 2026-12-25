from dataclasses import replace

import pytest

from strasio.codes.nbr7190 import structural_class
from strasio.core import Member, RectangularSection


def test_slenderness_of_example_11(examples):
    given, expected = examples["11"]["input"], examples["11"]["expected"]
    column = Member(
        section=RectangularSection(given["b"], given["h"]),
        material=structural_class(given["strength_class"]),
        length=given["L0"],
    )
    assert column.slenderness_x == pytest.approx(expected["slenderness"], rel=1e-3)
    assert column.slenderness_y == pytest.approx(expected["slenderness"], rel=1e-3)


def test_each_axis_uses_its_own_effective_length():
    member = Member(
        section=RectangularSection(60, 160),
        material=structural_class("C24"),
        length=3000,
        effective_length_y=1500,
    )
    assert member.buckling_length_x == 3000
    assert member.buckling_length_y == 1500
    assert member.slenderness_x == pytest.approx(3000 * 12**0.5 / 160)
    assert member.slenderness_y == pytest.approx(1500 * 12**0.5 / 60)


def test_a_copy_with_another_length_does_not_keep_the_old_buckling_length():
    short = Member(
        section=RectangularSection(60, 160), material=structural_class("C24"), length=300
    )
    longer = replace(short, length=3000)
    assert longer.buckling_length_x == longer.buckling_length_y == 3000
    fixed = replace(short, length=3000, effective_length_x=1950)
    assert fixed.buckling_length_x == 1950


def test_invalid_lengths_are_rejected():
    section, material = RectangularSection(60, 160), structural_class("C24")
    with pytest.raises(ValueError, match="length"):
        Member(section=section, material=material, length=0)
    with pytest.raises(ValueError, match="effective_length_x"):
        Member(section=section, material=material, length=3000, effective_length_x=-1)
