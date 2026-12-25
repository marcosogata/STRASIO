import pytest

from strasio.codes.nbr7190 import (
    CLEAR_WOOD_CLASSES,
    STRUCTURAL_CLASSES,
    Timber,
    WoodType,
    clear_wood_class,
    structural_class,
)

SOFTWOODS = [name for name in STRUCTURAL_CLASSES if name.startswith("C")]
HARDWOODS = [name for name in STRUCTURAL_CLASSES if name.startswith("D")]


def test_all_classes_of_the_standard_are_available():
    assert (len(SOFTWOODS), len(HARDWOODS), len(CLEAR_WOOD_CLASSES)) == (12, 8, 5)


def test_c24():
    c24 = structural_class("C24")
    assert c24.wood_type is WoodType.SOFTWOOD
    assert (c24.fm_k, c24.ft0_k, c24.fc0_k, c24.fv_k, c24.fc90_k) == (24, 14, 21, 4.0, 2.5)
    assert (c24.E, c24.E_05, c24.G) == pytest.approx((11_000, 7_400, 700))
    assert (c24.density_k, c24.density) == (350, 420)


def test_native_d40_of_example_2(examples):
    d40 = clear_wood_class("D40")
    assert d40.fc0_k == d40.ft0_k == d40.fm_k == 40
    assert d40.fv_k == 6
    assert d40.E_05 == pytest.approx(examples["02"]["expected"]["E0_05"], rel=1e-3)
    assert d40.fc90_k is None


def test_same_name_in_both_tables_is_a_different_timber():
    assert clear_wood_class("D40").fc0_k == 40
    assert structural_class("D40").fc0_k == 26
    assert clear_wood_class("D40").name != structural_class("D40").name


@pytest.mark.parametrize("name", STRUCTURAL_CLASSES)
def test_table_3_values_are_consistent(name):
    """Relations that hold in the table and would expose a typing mistake."""
    timber = structural_class(name)
    assert timber.fm_k == int(name[1:])
    assert timber.ft0_k == pytest.approx(0.6 * timber.fm_k, abs=0.5)
    assert timber.fc0_k == pytest.approx(5 * timber.fm_k**0.45, abs=0.75)
    assert timber.G == pytest.approx(timber.E / 16, abs=65)
    assert timber.density / timber.density_k == pytest.approx(1.2, abs=0.03)
    assert timber.E_05 < timber.E
    assert timber.ft90_k == (0.4 if timber.wood_type is WoodType.SOFTWOOD else 0.6)


@pytest.mark.parametrize("group", [SOFTWOODS, HARDWOODS])
def test_properties_never_decrease_with_the_class(group):
    timbers = [structural_class(name) for name in group]
    for field in ("ft0_k", "fc0_k", "fc90_k", "fv_k", "E", "E_05", "E_90", "G", "density_k"):
        values = [getattr(timber, field) for timber in timbers]
        assert values == sorted(values), field


def test_unknown_class_is_rejected():
    with pytest.raises(ValueError, match="C25"):
        structural_class("C25")
    with pytest.raises(ValueError, match="D35"):
        clear_wood_class("D35")


def test_user_defined_timber():
    values = dict(
        name="my species",
        wood_type=WoodType.HARDWOOD,
        fm_k=45,
        ft0_k=45,
        fc0_k=45,
        fv_k=6,
        E=15_000,
        E_05=10_500,
        E_90=750,
        G=937.5,
        density_k=700,
        density=840,
    )
    assert Timber(**values).fc0_k == 45
    with pytest.raises(ValueError, match="fv_k"):
        Timber(**{**values, "fv_k": 0})
