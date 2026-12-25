"""Modification factors and design values. NBR 7190-1:2022, 5.8."""

from dataclasses import dataclass

from strasio.codes.nbr7190.moisture import MoistureClass
from strasio.codes.nbr7190.timber import Timber, WoodType
from strasio.core.duration import LoadDuration

GAMMA_NORMAL = 1.4
"""Partial factor for normal stresses, ultimate limit states. 5.8.5."""

GAMMA_SHEAR = 1.8
"""Partial factor for shear stresses, ultimate limit states. 5.8.5."""

# NBR 7190-1:2022, Table 4: (solid, glued and LVL; recomposed wood)
_KMOD1 = {
    LoadDuration.PERMANENT: (0.60, 0.30),
    LoadDuration.LONG: (0.70, 0.45),
    LoadDuration.MEDIUM: (0.80, 0.65),
    LoadDuration.SHORT: (0.90, 0.90),
    LoadDuration.INSTANTANEOUS: (1.10, 1.10),
}

# NBR 7190-1:2022, Table 5: (solid, glued and LVL; recomposed wood)
_KMOD2 = {
    MoistureClass.CLASS_1: (1.00, 1.00),
    MoistureClass.CLASS_2: (0.90, 0.95),
    MoistureClass.CLASS_3: (0.80, 0.93),
    MoistureClass.CLASS_4: (0.70, 0.90),
}


def kmod_factors(
    duration: LoadDuration, moisture: MoistureClass | int, *, recomposed: bool = False
) -> tuple[float, float]:
    """Factors kmod1 and kmod2. NBR 7190-1:2022, 5.8.4, Tables 4 and 5.

    ``recomposed`` selects the column of recomposed wood, such as OSB and MDF.
    """
    column = 1 if recomposed else 0
    return _KMOD1[LoadDuration(duration)][column], _KMOD2[MoistureClass(moisture)][column]


def kmod(
    duration: LoadDuration, moisture: MoistureClass | int, *, recomposed: bool = False
) -> float:
    """Modification factor kmod = kmod1 * kmod2.

    NBR 7190-1:2022, 5.8.4. The options are those of ``kmod_factors``.
    """
    kmod1, kmod2 = kmod_factors(duration, moisture, recomposed=recomposed)
    return kmod1 * kmod2


@dataclass(frozen=True, kw_only=True)
class DesignValues:
    """Design strengths and effective stiffness for one combination, MPa."""

    timber: Timber
    """Timber the values belong to."""
    kmod: float
    fm_d: float
    """Bending."""
    ft0_d: float
    """Tension parallel to the grain."""
    fc0_d: float
    """Compression parallel to the grain."""
    fv_d: float
    """Shear parallel to the grain."""
    E_ef: float
    """Effective modulus for lateral stability of beams and bracing. 5.8.7."""


def design_values(
    timber: Timber, duration: LoadDuration, moisture: MoistureClass | int
) -> DesignValues:
    """Design values of sawn or round timber. NBR 7190-1:2022, 5.8.3 to 5.8.7.

    Glued laminated timber also needs kmod3 (INT-03), which is not covered yet.
    """
    factor = kmod(duration, moisture)
    fc0_d = factor * timber.fc0_k / GAMMA_NORMAL
    if timber.fv_k is not None:
        fv_d = factor * timber.fv_k / GAMMA_SHEAR
    else:
        # 6.4.2, only without a known shear strength (INT-02).
        fv_d = (0.12 if timber.wood_type is WoodType.SOFTWOOD else 0.10) * fc0_d
    return DesignValues(
        timber=timber,
        kmod=factor,
        fm_d=factor * timber.fm_k / GAMMA_NORMAL,
        ft0_d=factor * timber.ft0_k / GAMMA_NORMAL,
        fc0_d=fc0_d,
        fv_d=fv_d,
        E_ef=factor * timber.E,
    )
