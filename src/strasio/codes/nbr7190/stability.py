"""Buckling of columns and lateral stability of beams. NBR 7190-1:2022, 6.5."""

from enum import Enum
from math import isfinite, pi, sqrt

from strasio.codes.nbr7190.design_values import DesignValues
from strasio.codes.nbr7190.normal_stress import bending, compression
from strasio.codes.nbr7190.timber import Timber
from strasio.core._validation import require_positive

MAX_SLENDERNESS = 140
"""For members in compression. NBR 7190-1:2022, 6.5.3."""

BETA_C_SOLID = 0.2
"""Straightness factor of sawn and round timber. NBR 7190-1:2022, 6.5.5.

Valid for members whose bow at midspan is at most L/300 (6.5.2).
"""

_NEGLIGIBLE_SLENDERNESS = 0.3


class EndConditions(Enum):
    """Design values of KE, so that L0 = KE L. NBR 7190-1:2022, 6.5.3, Table 7.

    Each name gives the condition of one end and of the other. "Sway" means
    that the end can move sideways.
    """

    FIXED_FIXED = 0.65
    PINNED_FIXED = 0.80
    PINNED_PINNED = 1.00
    SWAY_FIXED_FIXED = 1.20
    """Rotation prevented at both ends, one of them free to sway."""
    FREE_FIXED = 2.10
    """Cantilever column."""
    SWAY_FIXED_PINNED = 2.40
    """One end cannot rotate but can sway, the other is pinned."""

    def effective_length(self, length: float) -> float:
        require_positive(length=length)
        return self.value * length


def relative_slenderness(slenderness: float, timber: Timber) -> float:
    """Relative slenderness. NBR 7190-1:2022, 6.5.4."""
    require_positive(slenderness=slenderness)
    return slenderness / pi * sqrt(timber.fc0_k / timber.E_05)


def buckling_factor(relative: float, beta_c: float = BETA_C_SOLID) -> float:
    """Factor kc that reduces fc0,d. NBR 7190-1:2022, 6.5.5."""
    require_positive(relative=relative, beta_c=beta_c)
    if relative <= _NEGLIGIBLE_SLENDERNESS:
        return 1.0
    k = 0.5 * (1 + beta_c * (relative - 0.3) + relative**2)
    return 1 / (k + sqrt(k**2 - relative**2))


def column_stability(
    sigma_c: float,
    sigma_x: float,
    sigma_y: float,
    values: DesignValues,
    slenderness_x: float,
    slenderness_y: float,
    k_m: float,
) -> tuple[float, float] | None:
    """Both stability equations of a sawn or round column, with or without bending.

    NBR 7190-1:2022, 6.5.5. The first ratio is for buckling about x and the
    second about y. Returns None when both relative slendernesses are up to 0.3,
    because then the section checks of 6.3.3 and 6.3.7 are enough. Those checks
    are always required too, and so is the limit of ``MAX_SLENDERNESS``.

    ``sigma_x`` and ``sigma_y`` must include the first-order moments from
    lateral loads, eccentric axial forces, design curvature and imposed
    deformations. The function does not add any of them. An accidental bow up to
    L/300 needs no moment, because ``BETA_C_SOLID`` covers it (INT-17).
    """
    about_x, about_y = bending(sigma_x, sigma_y, values.fm_d, k_m)
    compression(sigma_c, values.fc0_d)  # validates sigma_c even when nothing is returned
    relative_x = relative_slenderness(slenderness_x, values.timber)
    relative_y = relative_slenderness(slenderness_y, values.timber)
    if max(relative_x, relative_y) <= _NEGLIGIBLE_SLENDERNESS:
        return None
    return (
        compression(sigma_c, buckling_factor(relative_x) * values.fc0_d) + about_x,
        compression(sigma_c, buckling_factor(relative_y) * values.fc0_d) + about_y,
    )


def lateral_factor(b: float, h: float) -> float:
    """Factor beta_M, with beta_E = 4 and gamma_f = 1.4. NBR 7190-1:2022, 6.5.6.

    ``h`` is measured in the plane of the load. The standard gives values for
    h/b from 1 on, so flat beams are not covered.
    """
    require_positive(b=b, h=h)
    if h < b:
        raise ValueError(f"h ({h}) must not be smaller than b ({b}); 6.5.6 does not cover it")
    ratio = h / b
    return 4 / pi * 4 / 1.4 * ratio**1.5 / sqrt(ratio - 0.63)


def lateral_stability(
    sigma_m: float, unbraced_length: float, b: float, h: float, values: DesignValues
) -> float:
    """Ratio of the condition that waives a detailed lateral stability check.

    NBR 7190-1:2022, 6.5.6, for solid rectangular sections in bending about one
    axis. Other sections need an individual study (6.5.7).

    A ratio up to 1.0 meets the clause only if the beam also passes the bending
    check of 6.3.4, which this function does not repeat. Above 1.0, the clause
    asks for a validated theory, so the beam is not proven safe.

    ``unbraced_length`` is the distance L1 between points of the compressed edge
    that cannot move sideways. The sections at the supports must not rotate
    about the beam axis.

    The first condition limits L1/b. If it fails, the second one limits the
    compressive stress ``sigma_m`` instead. The ratio belongs to the condition
    that decides.
    """
    require_positive(unbraced_length=unbraced_length)
    if not (isfinite(sigma_m) and sigma_m >= 0):
        raise ValueError(f"sigma_m must be zero or a positive number, got {sigma_m}")
    demand = lateral_factor(b, h) * unbraced_length / b
    by_length = demand * values.fm_d / values.E_ef
    if by_length <= 1:
        return by_length
    return demand * sigma_m / values.E_ef
