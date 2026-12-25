import pytest

from strasio.codes.nbr7190 import structural_class
from strasio.codes.nbr7190.deflection import DeflectionLimits
from strasio.codes.nbr8681 import PermanentAction, PermanentType, VariableAction, VariableType
from strasio.core import CircularSection, LoadDuration, Member, RectangularSection, Supports
from strasio.core.beam import max_deflection
from strasio.quick_check import check_beam

DEAD = PermanentAction("dead", PermanentType.GENERAL_CONSTRUCTION)
WIND = VariableAction("wind", VariableType.WIND, LoadDuration.INSTANTANEOUS)
LOAD = 500 * 9.81 / 1000
FIXED = [Supports.CANTILEVER, Supports.FIXED_FIXED, Supports.FIXED_PINNED]


def _beam(length=5000, b=150, h=400):
    return Member(section=RectangularSection(b, h), material=structural_class("C24"), length=length)


def _check(supports, length=5000, **options):
    return check_beam(
        _beam(length), {DEAD: LOAD}, 2, supports=supports, grouped_permanent=True, **options
    )


def _says(report, text):
    return any(text in item for item in report.not_checked)


def _names(report):
    return {check.name for check in report.checks}


# Solved by hand: 150 x 400 mm, C24, moisture class 2, q_k = 5.152 and q_d = 6.955 N/mm,
# f_m,d = 9.257 MPa and f_v,d = 1.2 MPa. The section and the loads are those of example 8.
def test_cantilever_solved_by_hand():
    report = _check(Supports.CANTILEVER, 2500, free_end_braced=True)
    moment, shear = 6.9555 * 2500**2 / 2, 6.9555 * 2500
    assert report["bending"].ratio == pytest.approx(moment / 4e6 / 9.257, rel=1e-3)
    assert report["shear"].ratio == pytest.approx(1.5 * shear / 60_000 / 1.2, rel=1e-3)
    assert report["lateral stability"].ratio == pytest.approx(16.667 / 57.81, rel=1e-3)
    elastic = 5.1522 * 2500**4 / (8 * 11_000 * 8e8) + 1.2 * 5.1522 * 2500**2 / (2 * 700 * 60_000)
    assert elastic == pytest.approx(3.319, rel=1e-3)
    assert report["instantaneous deflection"].ratio == pytest.approx(elastic / 10, rel=1e-3)
    assert report["final deflection"].ratio == pytest.approx(1.8 * elastic / (2500 / 150), rel=1e-3)
    net = report["net final deflection"].ratio
    assert net == pytest.approx(1.8 * elastic / (2500 / 175), rel=1e-3)
    assert report.governing.name == "bending"


def test_fixed_at_both_ends_solved_by_hand():
    report = _check(Supports.FIXED_FIXED)
    assert report["bending"].ratio == pytest.approx(6.9555 * 5000**2 / 12 / 4e6 / 9.257, rel=1e-3)
    assert report["shear"].ratio == pytest.approx(_check(Supports.PINNED_PINNED)["shear"].ratio)
    elastic = 5.1522 * 5000**4 / (384 * 11_000 * 8e8) + 1.2 * 5.1522 * 5000**2 / (8 * 700 * 60_000)
    assert report["net final deflection"].ratio == pytest.approx(1.8 * elastic / (5000 / 350), 1e-3)
    assert report.governing.name == "lateral stability"


def test_fixed_and_pinned_solved_by_hand():
    report = _check(Supports.FIXED_PINNED)
    assert report["bending"].ratio == pytest.approx(6.9555 * 5000**2 / 8 / 4e6 / 9.257, rel=1e-3)
    shear = 5 / 8 * 6.9555 * 5000
    assert report["shear"].ratio == pytest.approx(1.5 * shear / 60_000 / 1.2, rel=1e-3)
    assert report["net final deflection"].demand == pytest.approx(1.8 * 2.511, rel=1e-3)
    assert report["net final deflection"].capacity == pytest.approx(5000 / 350)


def test_the_same_beam_fails_as_a_cantilever():
    assert _check(Supports.PINNED_PINNED).passes
    assert not _check(Supports.CANTILEVER).passes


def test_simply_supported_is_the_default():
    default = check_beam(_beam(), {DEAD: LOAD}, 2, grouped_permanent=True)
    assert default == _check(Supports.PINNED_PINNED)


def test_free_end_that_may_rotate_leaves_lateral_stability_out():
    free = _check(Supports.CANTILEVER, 2500)
    assert "lateral stability" not in _names(free)
    assert _says(free, "free end may rotate")
    assert not _says(free, "rotation of the beam prevented")
    braced = _check(Supports.CANTILEVER, 2500, free_end_braced=True)
    assert "lateral stability" in _names(braced)
    assert not _says(braced, "free end may rotate")
    assert _says(braced, "rotation of the beam prevented")


@pytest.mark.parametrize("section", [RectangularSection(300, 50), CircularSection(200)])
def test_free_end_only_matters_where_the_clause_applies(section):
    member = Member(section=section, material=structural_class("C24"), length=1000)
    report = check_beam(member, {DEAD: 0.1}, 1, supports=Supports.CANTILEVER)
    assert not _says(report, "free end may rotate")


@pytest.mark.parametrize("supports", [Supports.PINNED_PINNED, *FIXED[1:]])
def test_free_end_braced_needs_a_cantilever(supports):
    with pytest.raises(ValueError, match="free_end_braced"):
        _check(supports, free_end_braced=True)


def test_each_edge_of_a_cantilever_has_its_own_lateral_supports():
    beam = _beam(1500, 50, 250)
    options = {
        "supports": Supports.CANTILEVER,
        "free_end_braced": True,
        "include_self_weight": False,
    }

    def ratio(load, **braces):
        return check_beam(beam, {WIND: load}, 1, **braces, **options)["lateral stability"].ratio

    assert ratio(0.1, unbraced_length=500) == pytest.approx(ratio(0.1) / 3)
    assert ratio(0.1, unbraced_length_uplift=500) == pytest.approx(ratio(0.1))
    assert ratio(-0.1, unbraced_length_uplift=500) == pytest.approx(ratio(-0.1) / 3)


@pytest.mark.parametrize("supports", FIXED[1:])
@pytest.mark.parametrize("load", [0.1, -0.1])
def test_both_edges_count_in_beams_with_fixed_ends(supports, load):
    beam = _beam(1500, 50, 250)

    def ratio(**braces):
        report = check_beam(
            beam, {WIND: load}, 1, supports=supports, include_self_weight=False, **braces
        )
        return report["lateral stability"].ratio

    whole = ratio()
    assert ratio(unbraced_length=500) == ratio(unbraced_length_uplift=500) == whole
    both = ratio(unbraced_length=500, unbraced_length_uplift=750)
    assert both == pytest.approx(whole / 2)


@pytest.mark.parametrize("supports", FIXED)
def test_fixed_end_connection_is_reported(supports):
    assert _says(_check(supports), "connection at the fixed end")
    assert not _says(_check(Supports.PINNED_PINNED), "connection at the fixed end")


def test_bearing_only_where_there_is_a_simple_support():
    simple = _check(Supports.PINNED_PINNED, bearing_length=100)["bearing"].demand
    propped = _check(Supports.FIXED_PINNED, bearing_length=100)["bearing"].demand
    assert 0.75 * simple < propped < simple
    assert _says(_check(Supports.FIXED_PINNED), "bearing on the supports")
    for supports in (Supports.CANTILEVER, Supports.FIXED_FIXED):
        assert not _says(_check(supports), "bearing on the supports")
        with pytest.raises(ValueError, match="bearing_length does not apply"):
            _check(supports, bearing_length=100)


@pytest.mark.parametrize("supports", list(Supports))
def test_uplift_needs_anchorage_only_at_simple_supports(supports):
    report = check_beam(_beam(), {WIND: -2.0}, 1, supports=supports, include_self_weight=False)
    assert _says(report, "anchorage") == supports.has_simple_support


def test_brittle_finishes_of_a_cantilever():
    report = check_beam(
        _beam(2000), {DEAD: 1.0, WIND: 1.0}, 1, supports=Supports.CANTILEVER, brittle_finishes=True
    )
    check = report["deflection from variable actions"]
    assert check.capacity == pytest.approx(2000 / 250)
    assert check.demand == pytest.approx(max_deflection(1.0, _beam(2000), Supports.CANTILEVER))


@pytest.mark.parametrize("supports", FIXED[1:])
def test_brittle_finishes_of_a_span_with_fixed_ends(supports):
    report = check_beam(
        _beam(3000), {DEAD: 1.0, WIND: 1.0}, 1, supports=supports, brittle_finishes=True
    )
    pinned = check_beam(_beam(3000), {DEAD: 1.0, WIND: 1.0}, 1, brittle_finishes=True)
    name = "deflection from variable actions"
    assert report[name].capacity == pinned[name].capacity == pytest.approx(3000 / 500)


@pytest.mark.parametrize("supports", list(Supports))
def test_given_limits_replace_the_default_ones(supports):
    limits = DeflectionLimits(instantaneous=100, final=110, net_final=120)
    report = _check(supports, limits=limits)
    assert report["instantaneous deflection"].capacity == pytest.approx(5000 / 100)
    assert report["final deflection"].capacity == pytest.approx(5000 / 110)
    assert report["net final deflection"].capacity == pytest.approx(5000 / 120)


def test_bearing_beside_a_fixed_end_warns_about_its_rotation():
    text = "larger reaction at the simple support"
    assert _says(_check(Supports.FIXED_PINNED, bearing_length=100), text)
    assert not _says(_check(Supports.FIXED_PINNED), text)
    assert not _says(_check(Supports.PINNED_PINNED, bearing_length=100), text)


def test_supports_must_come_from_the_enumeration():
    with pytest.raises(TypeError, match="supports"):
        _check("cantilever")


def test_camber_uses_the_deflection_of_the_right_beam():
    # Two thirds of the permanent deflection: 3.48 mm simply supported and 0.94 mm fixed.
    _check(Supports.PINNED_PINNED, camber=3)
    _check(Supports.FIXED_FIXED, camber=0.9)
    with pytest.raises(ValueError, match="camber"):
        _check(Supports.FIXED_FIXED, camber=1)
