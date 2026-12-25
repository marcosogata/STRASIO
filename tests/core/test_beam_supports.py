import pytest

from strasio.codes.nbr7190 import structural_class
from strasio.core import Member, RectangularSection, Supports
from strasio.core.beam import max_deflection, max_moment, max_shear, simple_support_reaction


def _beam(length=5000, height=400):
    return Member(
        section=RectangularSection(150, height), material=structural_class("C24"), length=length
    )


# Load in kN/m, span in m, moment in kN m and shear in kN, solved by the three-moment equation.
@pytest.mark.parametrize(
    ("supports", "load", "span", "moment", "shear"),
    [
        (Supports.PINNED_PINNED, 8, 4, 16, 16),
        (Supports.FIXED_FIXED, 8, 6, 24, 24),
        (Supports.FIXED_PINNED, 8, 4, 16, 20),
        (Supports.CANTILEVER, 8, 2, 16, 16),
    ],
)
def test_moment_and_shear(supports, load, span, moment, shear):
    assert max_moment(load, span * 1000, supports) == pytest.approx(moment * 1e6)
    assert max_shear(load, span * 1000, supports) == pytest.approx(shear * 1e3)


def _integrate(beam, supports, load, n=20_000):
    """Largest deflection by numerical integration, from the statics of the beam."""
    E, G, L = beam.material.E, beam.material.G, beam.length
    inertia, area = 150 * beam.section.height**3 / 12, 150 * beam.section.height
    dx = L / n

    def run(reaction, end_moment):
        """Fixed at x = 0. The far end carries an upward reaction and a hogging moment."""
        slope = deflection = largest = 0.0
        for i in range(n):
            x = L - (i + 0.5) * dx  # distance to the far end
            moment = reaction * x - load * x**2 / 2 - end_moment
            shear = load * x - reaction
            middle = slope - moment / (E * inertia) * dx / 2
            deflection += (middle + 1.2 * shear / (G * area)) * dx
            slope -= moment / (E * inertia) * dx
            largest = max(largest, deflection)
        return deflection, slope, largest

    if supports is Supports.CANTILEVER:
        return run(0, 0)[2]
    if supports is Supports.FIXED_FIXED:
        return run(load * L / 2, load * L**2 / 12)[2]
    low, high = 0.0, load * L
    for _ in range(40):
        middle = (low + high) / 2
        low, high = (middle, high) if run(middle, 0)[0] > 0 else (low, middle)
    return run(low, 0)[2]


@pytest.mark.parametrize("height", [200, 400, 1000])
@pytest.mark.parametrize("supports", [Supports.CANTILEVER, Supports.FIXED_FIXED])
def test_deflection_matches_numerical_integration(supports, height):
    beam = _beam(height=height)
    assert max_deflection(5, beam, supports) == pytest.approx(
        _integrate(beam, supports, 5), rel=1e-4
    )


@pytest.mark.parametrize("height", [200, 1000])
def test_fixed_and_pinned_deflection_matches_numerical_integration(height):
    beam = _beam(height=height)
    numerical = _integrate(beam, Supports.FIXED_PINNED, 5, n=2000)
    assert max_deflection(5, beam, Supports.FIXED_PINNED) == pytest.approx(numerical, rel=1e-3)


def test_slender_fixed_and_pinned_beam_approaches_the_usual_tables():
    beam = _beam(length=100_000, height=100)
    bending = 2 * 100_000**4 / (beam.material.E * 150 * 100**3 / 12)
    assert max_deflection(2, beam, Supports.FIXED_PINNED) == pytest.approx(
        bending / 184.6, rel=1e-3
    )
    reaction = simple_support_reaction(2, beam, Supports.FIXED_PINNED)
    assert reaction == pytest.approx(3 / 8 * 2 * 100_000, rel=1e-3)


def test_shear_deformation_loads_the_simple_support_more():
    deep = _beam(length=3000, height=600)
    assert simple_support_reaction(2, deep, Supports.FIXED_PINNED) > 3 / 8 * 2 * 3000
    assert simple_support_reaction(2, deep) == 3000


@pytest.mark.parametrize("supports", list(Supports))
def test_uplift_changes_the_sign(supports):
    beam = _beam()
    assert max_moment(-2, 5000, supports) == -max_moment(2, 5000, supports)
    assert max_shear(-2, 5000, supports) == -max_shear(2, 5000, supports)
    assert max_deflection(-2, beam, supports) == pytest.approx(-max_deflection(2, beam, supports))
    assert max_deflection(0, beam, supports) == 0


@pytest.mark.parametrize("supports", [Supports.CANTILEVER, Supports.FIXED_FIXED])
def test_only_some_beams_have_a_simple_support(supports):
    with pytest.raises(ValueError, match="no simple support"):
        simple_support_reaction(2, _beam(), supports)
