import pytest

from strasio.codes.nbr7190 import (
    characteristic_from_mean,
    moisture_class,
    stiffness_at_12_percent,
    strength_at_12_percent,
)


def test_example_3(examples):
    given, expected = examples["03"]["input"], examples["03"]["expected"]
    fc_12 = strength_at_12_percent(given["fc_med"], given["moisture"])
    assert fc_12 == pytest.approx(expected["fc_med_12"], rel=1e-3)
    assert stiffness_at_12_percent(given["E"], given["moisture"]) == pytest.approx(
        expected["E_12"], rel=1e-3
    )
    fc_k, fv_k = characteristic_from_mean(fc0_mean=fc_12, fv_mean=10)
    assert fc_k == pytest.approx(expected["fc_k_12"], rel=1e-3)
    assert fv_k == pytest.approx(5.4)


@pytest.mark.parametrize(
    ("humidity", "expected"),
    [(40, 1), (65, 1), (65.1, 2), (75, 2), (75.1, 3), (85, 3), (85.1, 4), (100, 4)],
)
def test_class_limits(humidity, expected):
    assert moisture_class(humidity) == expected


@pytest.mark.parametrize("humidity", [-1, 101, float("nan")])
def test_impossible_humidity_is_rejected(humidity):
    with pytest.raises(ValueError):
        moisture_class(humidity)


@pytest.mark.parametrize("moisture", [9.9, 25.1])
def test_correction_is_limited_to_the_range_of_the_standard(moisture):
    with pytest.raises(ValueError):
        strength_at_12_percent(40, moisture)
    with pytest.raises(ValueError):
        stiffness_at_12_percent(10_000, moisture)
