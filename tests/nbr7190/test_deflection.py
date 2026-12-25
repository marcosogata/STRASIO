from math import nan

import pytest

from strasio.codes.nbr7190.deflection import (
    CANTILEVER_LIMITS,
    SPAN_LIMITS,
    DeflectionLimits,
    brittle_finishes_limit,
    creep_factor,
    final_deflection,
    max_camber,
)


def test_example_8_final_deflection(examples):
    given, expected = examples["08"]["input"], examples["08"]["expected"]
    final = final_deflection(expected["w_inst"], given["moisture_class"])
    assert final == pytest.approx(expected["w_fin"], rel=1e-3)
    assert given["L"] / SPAN_LIMITS.instantaneous == pytest.approx(expected["w_inst_lim"])
    assert given["L"] / SPAN_LIMITS.final == pytest.approx(expected["w_fin_lim"], rel=1e-3)


def test_table_20():
    assert [creep_factor(moisture) for moisture in (1, 2, 3, 4)] == [0.6, 0.8, 0.8, 2.0]
    with pytest.raises(ValueError):
        creep_factor(5)


def test_table_21_strictest_values():
    assert SPAN_LIMITS == DeflectionLimits(instantaneous=500, final=300, net_final=350)
    assert CANTILEVER_LIMITS == DeflectionLimits(instantaneous=250, final=150, net_final=175)


def test_brittle_finishes():
    assert brittle_finishes_limit(5000) == 10
    assert brittle_finishes_limit(9000) == 15
    assert brittle_finishes_limit(2000, cantilever=True) == 8
    assert brittle_finishes_limit(5000, cantilever=True) == 15


def test_max_camber():
    assert max_camber(9) == pytest.approx(6)


@pytest.mark.parametrize("bad", [0, -1, nan])
def test_invalid_input_is_rejected(bad):
    for call in (brittle_finishes_limit, max_camber):
        with pytest.raises(ValueError, match="positive"):
            call(bad)
    for name in ("instantaneous", "final", "net_final"):
        with pytest.raises(ValueError, match=name):
            DeflectionLimits(**{name: bad})
