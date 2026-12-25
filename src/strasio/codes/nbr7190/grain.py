"""Strength across the grain and at an angle to it. NBR 7190-1:2022, 6.2 and 6.3.3."""

from math import cos, isfinite, radians, sin

from strasio.codes.nbr7190.design_values import GAMMA_NORMAL, DesignValues
from strasio.codes.nbr7190.timber import Timber
from strasio.core._validation import require_positive

# NBR 7190-1:2022, Table 6: (bearing length along the grain in mm, alpha_n)
_TABLE_6 = (
    (10, 2.00),
    (20, 1.70),
    (30, 1.55),
    (40, 1.40),
    (50, 1.30),
    (75, 1.15),
    (100, 1.10),
    (150, 1.00),
)

_ANGLE_WITHOUT_REDUCTION = 6
"""Degrees. NBR 7190-1:2022, 6.2.8."""


def bearing_factor(length: float, end_distance: float) -> float:
    """Factor alpha_n for bearing over a short length. NBR 7190-1:2022, 6.2.4, Table 6.

    ``length`` is measured along the grain and ``end_distance`` goes from the
    loaded area to the nearest end of the member, both in mm. For washers,
    ``length`` is the diameter or side. The standard gives no value below 10 mm;
    the factor for 10 mm is kept there, which is on the safe side.
    """
    require_positive(length=length)
    if not (isfinite(end_distance) and end_distance >= 0):
        raise ValueError(f"end_distance must be zero or a positive number, got {end_distance}")
    if end_distance < 75 or length >= 150:
        return 1.0
    if length <= _TABLE_6[0][0]:
        return _TABLE_6[0][1]
    for (x0, y0), (x1, y1) in zip(_TABLE_6, _TABLE_6[1:], strict=False):
        if length <= x1:
            return y0 + (y1 - y0) * (length - x0) / (x1 - x0)
    raise AssertionError("unreachable: lengths of 150 mm or more return earlier")


def compression_perpendicular(timber: Timber, values: DesignValues, alpha_n: float = 1.0) -> float:
    """Design compressive strength perpendicular to the grain, MPa.

    NBR 7190-1:2022, 6.3.3. INT-01: the smaller of 0.25 fc0,d alpha_n and the
    value from Table 3. INT-11: alpha_n does not multiply the table value.
    ``alpha_n`` is the result of ``bearing_factor``, not a length.
    """
    if not 1 <= alpha_n <= 2:
        raise ValueError(f"alpha_n must be from 1 to 2, got {alpha_n}")
    from_parallel = 0.25 * values.fc0_d * alpha_n
    if timber.fc90_k is None:
        return from_parallel
    return min(from_parallel, values.kmod * timber.fc90_k / GAMMA_NORMAL)


def tension_perpendicular(timber: Timber, values: DesignValues) -> float:
    """Design tensile strength perpendicular to the grain, MPa.

    Only for the Hankinson formula: NBR 7190-1:2022, 6.2.3, does not allow the
    safety of a member to depend on it. INT-13: the smaller of 0.06 ft0,d and
    the value from Table 3.
    """
    from_parallel = 0.06 * values.ft0_d
    if timber.ft90_k is None:
        return from_parallel
    return min(from_parallel, values.kmod * timber.ft90_k / GAMMA_NORMAL)


def strength_at_angle(f0: float, f90: float, angle: float) -> float:
    """Strength at an angle to the grain, in degrees. Hankinson formula.

    NBR 7190-1:2022, 6.2.8. Angles up to 6 degrees need no reduction. ``f0`` and
    ``f90`` are the strengths parallel and perpendicular to the grain:

    - compression: fc0,d and ``compression_perpendicular``;
    - tension: ft0,d and ``tension_perpendicular``;
    - bending: fm,d and ``tension_perpendicular`` (INT-14).

    Near 90 degrees the tension result is not a usable strength: 6.2.3 does not
    allow safety to depend on tension perpendicular to the grain.
    """
    require_positive(f0=f0, f90=f90)
    if f90 > f0:
        raise ValueError(f"f90 ({f90}) must not be greater than f0 ({f0})")
    if not 0 <= angle <= 90:
        raise ValueError(f"angle must be from 0 to 90 degrees, got {angle}")
    if angle <= _ANGLE_WITHOUT_REDUCTION:
        return f0
    a = radians(angle)
    return f0 * f90 / (f0 * sin(a) ** 2 + f90 * cos(a) ** 2)
