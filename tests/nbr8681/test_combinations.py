from itertools import product

import pytest

from strasio.codes.nbr8681 import (
    ExceptionalAction,
    PermanentAction,
    PermanentType,
    VariableAction,
    VariableType,
    service_frequent,
    service_quasi_permanent,
    service_rare,
    ultimate_exceptional,
    ultimate_normal,
    ultimate_special,
)
from strasio.core import LoadDuration

TIMBER = PermanentAction("timber", PermanentType.TIMBER_PRECAST_OR_INDUSTRIALISED)
CONSTRUCTION = PermanentAction("construction", PermanentType.GENERAL_CONSTRUCTION)
ROOF = VariableAction("roof", VariableType.STORAGE_GARAGE_OR_ROOF, LoadDuration.LONG)
WIND = VariableAction("wind", VariableType.WIND, LoadDuration.INSTANTANEOUS)


@pytest.fixture
def effects(examples):
    given = examples["04"]["input"]
    return {
        "timber": given["N_timber"],
        "construction": given["N_construction"],
        "roof": given["N_roof_live"],
        "wind": given["N_wind"],
    }


def _extremes(combinations, effects):
    def effect(combination):
        return combination.effect(effects)

    return max(combinations, key=effect), min(combinations, key=effect)


def test_ultimate_combinations_of_example_4(examples, effects):
    expected = examples["04"]["expected"]
    combinations = ultimate_normal([TIMBER, CONSTRUCTION], [ROOF, WIND])
    highest, lowest = _extremes(combinations, effects)

    assert highest.effect(effects) == pytest.approx(expected["Sd_GQ"])
    assert str(highest) == "1.30 timber + 1.50 construction + 1.50 roof"
    assert highest.duration is LoadDuration.LONG

    assert lowest.effect(effects) == pytest.approx(expected["Sd_GW"])
    assert str(lowest) == "1.00 timber + 1.00 construction + 1.40 wind"
    assert lowest.duration is LoadDuration.INSTANTANEOUS

    only_permanent = [c for c in combinations if c.duration is LoadDuration.PERMANENT]
    assert _extremes(only_permanent, effects)[0].effect(effects) == pytest.approx(expected["Sd_G"])


def test_grouped_permanent_actions_of_example_4(examples, effects):
    combinations = ultimate_normal([TIMBER, CONSTRUCTION], grouped_permanent=True)
    assert [str(c) for c in combinations] == [
        "1.35 timber + 1.35 construction",
        "1.00 timber + 1.00 construction",
    ]
    assert combinations[0].effect(effects) == pytest.approx(
        examples["04"]["expected"]["Sd_G_grouped"]
    )


def test_service_combinations_of_example_4(examples, effects):
    expected = examples["04"]["expected"]
    actions = [TIMBER, CONSTRUCTION], [ROOF, WIND]
    highest, lowest = _extremes(service_rare(*actions), effects)
    assert highest.effect(effects) == pytest.approx(expected["rare_Q"])
    assert lowest.effect(effects) == pytest.approx(expected["rare_W"])
    highest, _ = _extremes(service_quasi_permanent(*actions), effects)
    assert highest.effect(effects) == pytest.approx(expected["quasi_permanent"])


def test_complete_list_for_one_permanent_and_two_variable_actions():
    assert {str(c) for c in ultimate_normal([TIMBER], [ROOF, WIND])} == {
        "1.30 timber",
        "1.00 timber",
        "1.30 timber + 1.50 roof",
        "1.00 timber + 1.50 roof",
        "1.30 timber + 1.50 roof + 0.84 wind",
        "1.00 timber + 1.50 roof + 0.84 wind",
        "1.30 timber + 1.40 wind",
        "1.00 timber + 1.40 wind",
        "1.30 timber + 1.40 wind + 1.20 roof",
        "1.00 timber + 1.40 wind + 1.20 roof",
    }
    assert {str(c) for c in service_rare([TIMBER], [ROOF, WIND])} == {
        "1.00 timber",
        "1.00 timber + 1.00 roof",
        "1.00 timber + 1.00 roof + 0.30 wind",
        "1.00 timber + 1.00 wind",
        "1.00 timber + 1.00 wind + 0.70 roof",
    }
    assert {str(c) for c in service_frequent([TIMBER], [ROOF, WIND])} == {
        "1.00 timber",
        "1.00 timber + 0.70 roof",
        "1.00 timber + 0.30 wind",
        "1.00 timber + 0.30 wind + 0.60 roof",
    }


def test_opposing_permanent_actions_use_their_own_factors():
    """One stabilises and the other does not, as in 5.1.4.1 and 5.1.7."""
    combinations = ultimate_normal([TIMBER, CONSTRUCTION])
    highest, _ = _extremes(combinations, {"timber": -4.0, "construction": 10.0})
    assert str(highest) == "1.00 timber + 1.50 construction"


def test_special_combinations():
    crane = VariableAction("crane", VariableType.CRANE_RUNWAY, LoadDuration.SHORT)
    combinations = {str(c) for c in ultimate_special([TIMBER], crane, [ROOF])}
    assert combinations == {
        "1.20 timber",
        "1.00 timber",
        "1.20 timber + 1.30 crane",
        "1.00 timber + 1.30 crane",
        "1.20 timber + 1.30 crane + 1.04 roof",
        "1.00 timber + 1.30 crane + 1.04 roof",
    }
    short = {str(c) for c in ultimate_special([TIMBER], crane, [ROOF], very_short=True)}
    assert "1.20 timber + 1.30 crane + 0.78 roof" in short


def test_exceptional_combinations():
    combinations = ultimate_exceptional([TIMBER], ExceptionalAction("impact"), [ROOF, WIND])
    assert {str(c) for c in combinations} >= {
        "1.15 timber + 1.00 impact",
        "1.15 timber + 1.00 impact + 0.80 roof + 0.60 wind",
        "1.00 timber + 1.00 impact",
    }
    assert all("impact" in str(c) for c in combinations)
    assert {c.duration for c in combinations} == {LoadDuration.INSTANTANEOUS}
    short = ultimate_exceptional([TIMBER], ExceptionalAction("impact"), [ROOF], very_short=True)
    assert "1.15 timber + 1.00 impact + 0.60 roof" in {str(c) for c in short}


def test_wind_directions_never_act_together():
    winds = [
        VariableAction(name, VariableType.WIND, LoadDuration.INSTANTANEOUS, exclusive_group="wind")
        for name in ("wind 0", "wind 90")
    ]
    for build in (ultimate_normal, service_rare):
        names = [{name for name, _ in c.factors} for c in build([TIMBER], [ROOF, *winds])]
        assert not any({"wind 0", "wind 90"} <= present for present in names)
        assert any({"wind 90", "roof"} <= present for present in names)


def test_truncated_action():
    tank = VariableAction("tank", VariableType.SILO_OR_TANK, LoadDuration.LONG, truncated=True)
    assert "1.30 timber + 1.20 tank" in {str(c) for c in ultimate_normal([TIMBER], [tank])}


def test_invalid_input_is_rejected():
    with pytest.raises(ValueError, match="repeated action names: roof"):
        ultimate_normal([TIMBER], [ROOF, ROOF])
    with pytest.raises(ValueError, match="at least one action"):
        ultimate_normal([])
    with pytest.raises(KeyError):
        ultimate_normal([TIMBER])[0].effect({"other": 1.0})


@pytest.mark.parametrize("signs", list(product((1, -1), repeat=4)))
def test_every_subset_of_accompanying_actions_is_listed(signs):
    actions = [
        VariableAction(f"live {i}", VariableType.RESIDENTIAL, LoadDuration.LONG) for i in range(4)
    ]
    effects = {
        a.name: sign * (i + 1) for i, (a, sign) in enumerate(zip(actions, signs, strict=True))
    }
    largest, _ = _extremes(ultimate_normal([], actions), effects)
    # Leading: 1.5. Accompanying: 1.5 x 0.5, only the ones that increase the effect.
    expected = max(
        1.5 * leader + sum(0.75 * e for n, e in effects.items() if n != name and e > 0)
        for name, leader in effects.items()
    )
    assert largest.effect(effects) == pytest.approx(expected)
