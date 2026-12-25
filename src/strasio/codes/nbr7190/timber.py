"""Timber properties and strength classes. NBR 7190-1:2022, 5.7.

The standard has two sets of classes, and D30, D40, D50 and D60 exist in both
with different values. A name alone is therefore ambiguous, so each set has its
own function:

- ``structural_class``: Table 3, from tests on structural members.
- ``clear_wood_class``: Table 2, native species, from tests on clear specimens.
"""

from dataclasses import dataclass
from enum import StrEnum

from strasio.core._validation import require_positive
from strasio.core.material import Material


class WoodType(StrEnum):
    SOFTWOOD = "softwood"
    HARDWOOD = "hardwood"


@dataclass(frozen=True, kw_only=True)
class Timber(Material):
    """Characteristic timber properties at 12 % moisture, MPa and kg/m3.

    Create it directly for timber outside the standard classes.
    """

    wood_type: WoodType
    fm_k: float
    """Bending."""
    ft0_k: float
    """Tension parallel to the grain."""
    fc0_k: float
    """Compression parallel to the grain."""
    fv_k: float | None
    """Shear parallel to the grain. None if unknown (INT-02)."""
    E_05: float
    """Fifth percentile of the modulus of elasticity."""
    E_90: float
    """Mean modulus of elasticity perpendicular to the grain."""
    density_k: float
    """Characteristic density, used in connections."""
    ft90_k: float | None = None
    """Tension perpendicular to the grain, if known."""
    fc90_k: float | None = None
    """Compression perpendicular to the grain, if known."""

    def __post_init__(self) -> None:
        super().__post_init__()
        object.__setattr__(self, "wood_type", WoodType(self.wood_type))
        names = ["fm_k", "ft0_k", "fc0_k", "E_05", "E_90", "density_k"]
        optional = ("fv_k", "ft90_k", "fc90_k")
        names += [name for name in optional if getattr(self, name) is not None]
        require_positive(**{name: getattr(self, name) for name in names})


# NBR 7190-1:2022, Table 3. Strengths in MPa, stiffness in GPa, density in kg/m3.
#        fm  ft0 ft90 fc0  fc90  fv   E0   E05  E90   G    rho_k rho_m
_TABLE_3 = {
    "C14": (14, 8, 0.4, 16, 2.0, 3.0, 7, 4.7, 0.2, 0.4, 290, 350),
    "C16": (16, 10, 0.4, 17, 2.2, 3.2, 8, 5.4, 0.3, 0.5, 310, 370),
    "C18": (18, 11, 0.4, 18, 2.2, 3.4, 9, 6.0, 0.3, 0.6, 320, 380),
    "C20": (20, 12, 0.4, 19, 2.3, 3.6, 9.5, 6.4, 0.3, 0.6, 330, 390),
    "C22": (22, 13, 0.4, 20, 2.4, 3.8, 10, 6.7, 0.3, 0.6, 340, 410),
    "C24": (24, 14, 0.4, 21, 2.5, 4.0, 11, 7.4, 0.4, 0.7, 350, 420),
    "C27": (27, 16, 0.4, 22, 2.6, 4.0, 12, 7.7, 0.4, 0.7, 370, 450),
    "C30": (30, 18, 0.4, 23, 2.7, 4.0, 12, 8.0, 0.4, 0.8, 380, 460),
    "C35": (35, 21, 0.4, 25, 2.8, 4.0, 13, 8.7, 0.4, 0.8, 400, 480),
    "C40": (40, 24, 0.4, 26, 2.9, 4.0, 14, 9.4, 0.5, 0.9, 420, 500),
    "C45": (45, 27, 0.4, 27, 3.1, 4.0, 15, 10, 0.5, 0.9, 440, 520),
    "C50": (50, 30, 0.4, 29, 3.2, 4.0, 16, 11, 0.5, 1.0, 460, 550),
    "D18": (18, 11, 0.6, 18, 7.5, 3.4, 9.5, 8, 0.6, 0.6, 475, 570),
    "D24": (24, 14, 0.6, 21, 7.8, 4.0, 10, 8.5, 0.7, 0.6, 485, 580),
    "D30": (30, 18, 0.6, 23, 8.0, 4.0, 11, 9.2, 0.7, 0.7, 530, 640),
    "D35": (35, 21, 0.6, 25, 8.1, 4.0, 12, 10, 0.8, 0.8, 540, 650),
    "D40": (40, 24, 0.6, 26, 8.3, 4.0, 13, 11, 0.9, 0.8, 560, 660),
    "D50": (50, 30, 0.6, 29, 9.3, 4.0, 14, 12, 0.9, 0.9, 620, 750),
    "D60": (60, 36, 0.6, 32, 11, 4.5, 17, 14, 1.1, 1.1, 700, 840),
    "D70": (70, 42, 0.6, 34, 13.5, 5.0, 20, 16.8, 1.33, 1.25, 900, 1080),
}

# NBR 7190-1:2022, Table 2. Strengths and stiffness in MPa, density in kg/m3.
#        fc0 fv  Ec0    rho_m
_TABLE_2 = {
    "D20": (20, 4, 10_000, 500),
    "D30": (30, 5, 12_000, 625),
    "D40": (40, 6, 14_500, 750),
    "D50": (50, 7, 16_500, 850),
    "D60": (60, 8, 19_500, 1000),
}

STRUCTURAL_CLASSES = tuple(_TABLE_3)
"""Names accepted by ``structural_class``."""

CLEAR_WOOD_CLASSES = tuple(_TABLE_2)
"""Names accepted by ``clear_wood_class``."""


def structural_class(name: str) -> Timber:
    """Strength class from tests on structural members. NBR 7190-1:2022, Table 3."""
    if name not in _TABLE_3:
        raise ValueError(f"unknown class {name!r}, use one of {', '.join(STRUCTURAL_CLASSES)}")
    fm, ft0, ft90, fc0, fc90, fv, e0, e05, e90, g, rho_k, rho_m = _TABLE_3[name]
    return Timber(
        name=f"{name} (Table 3)",
        wood_type=WoodType.SOFTWOOD if name.startswith("C") else WoodType.HARDWOOD,
        fm_k=fm,
        ft0_k=ft0,
        ft90_k=ft90,
        fc0_k=fc0,
        fc90_k=fc90,
        fv_k=fv,
        E=1000 * e0,
        E_05=1000 * e05,
        E_90=1000 * e90,
        G=1000 * g,
        density_k=rho_k,
        density=rho_m,
    )


def clear_wood_class(name: str) -> Timber:
    """Native hardwood class from tests on clear specimens. NBR 7190-1:2022, Table 2.

    Table 2 gives four properties. The others follow from the standard:

    - ft0 = fc0 (6.2.2) and fm = fc0 (6.3.4);
    - E_05 = 0.7 E and G = E / 16 (5.8.7);
    - E_90 = E / 20 (5.4);
    - characteristic density = mean density / 1.2 (6.2.5).
    """
    if name not in _TABLE_2:
        raise ValueError(f"unknown class {name!r}, use one of {', '.join(CLEAR_WOOD_CLASSES)}")
    fc0, fv, e0, rho_m = _TABLE_2[name]
    return Timber(
        name=f"{name} (Table 2)",
        wood_type=WoodType.HARDWOOD,
        fm_k=fc0,
        ft0_k=fc0,
        fc0_k=fc0,
        fv_k=fv,
        E=e0,
        E_05=0.7 * e0,
        E_90=e0 / 20,
        G=e0 / 16,
        density_k=rho_m / 1.2,
        density=rho_m,
    )


def characteristic_from_mean(*, fc0_mean: float, fv_mean: float) -> tuple[float, float]:
    """Characteristic (fc0_k, fv_k) of a species with known mean strengths at 12 %.

    NBR 7190-1:2022, 6.2.6. Only for species studied by a recognised laboratory.
    """
    require_positive(fc0_mean=fc0_mean, fv_mean=fv_mean)
    return 0.70 * fc0_mean, 0.54 * fv_mean
