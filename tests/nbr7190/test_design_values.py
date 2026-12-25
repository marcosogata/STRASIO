import pytest

from strasio.codes.nbr7190 import clear_wood_class, design_values, kmod, structural_class
from strasio.core import LoadDuration

STRENGTHS = {"fm_d": "fm_d", "ft0_d": "ft0_d", "fc0_d": "fc0_d", "fv0_d": "fv_d"}


def _design_values_of(given):
    find = clear_wood_class if given.get("table") == 2 else structural_class
    return design_values(
        find(given["strength_class"]), given["load_duration"], given["moisture_class"]
    )


def test_example_1(examples):
    given, expected = examples["01"]["input"], examples["01"]["expected"]
    values = _design_values_of(given)
    assert values.kmod == pytest.approx(expected["kmod"], rel=1e-3)
    assert values.fm_d == pytest.approx(expected["fm_d"], rel=1e-3)
    assert values.ft0_d == pytest.approx(expected["ft0_d"], rel=1e-3)
    assert values.fc0_d == pytest.approx(expected["fc0_d"], rel=1e-3)
    assert values.fv_d == pytest.approx(expected["fv0_d"], rel=1e-3)
    assert values.E_ef == pytest.approx(expected["E0_ef"], rel=1e-3)


def test_design_strengths_of_every_example(examples):
    compared = 0
    for number, example in examples.items():
        if "strength_class" not in example["input"]:
            continue
        values = _design_values_of(example["input"])
        for key, field in STRENGTHS.items():
            if key in example["expected"]:
                wanted = pytest.approx(example["expected"][key], rel=1e-3)
                assert getattr(values, field) == wanted, (number, key)
                compared += 1
    assert compared == 21


def test_kmod_tables():
    assert kmod(LoadDuration.INSTANTANEOUS, 1) == pytest.approx(1.10)
    assert kmod(LoadDuration.LONG, 4) == pytest.approx(0.70 * 0.70)
    assert kmod(LoadDuration.PERMANENT, 1, recomposed=True) == pytest.approx(0.30)
    assert kmod(LoadDuration.MEDIUM, 3, recomposed=True) == pytest.approx(0.65 * 0.93)


@pytest.mark.parametrize("recomposed", [False, True])
def test_kmod_falls_with_duration_and_moisture(recomposed):
    by_duration = [kmod(duration, 1, recomposed=recomposed) for duration in LoadDuration]
    by_moisture = [kmod(LoadDuration.LONG, m, recomposed=recomposed) for m in (1, 2, 3, 4)]
    assert by_duration == sorted(by_duration)
    assert by_moisture == sorted(by_moisture, reverse=True)


def test_invalid_classes_are_rejected():
    with pytest.raises(ValueError):
        kmod(LoadDuration.LONG, 5)
    with pytest.raises(ValueError):
        kmod("forever", 1)
