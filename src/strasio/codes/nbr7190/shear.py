"""Shear and torsion. NBR 7190-1:2022, 6.4.

Stresses in MPa, from absolute values of the design forces in N and N mm.
Compare every stress with fv,d. The standard gives no rule for shear and
torsion, or shear in two directions, acting together.
"""

from math import isfinite

from strasio.core._validation import require_positive
from strasio.core.section import Section


def beam_shear_stress(V_d: float, section: Section) -> float:
    """Maximum shear stress in a beam without notches. NBR 7190-1:2022, 6.4.2."""
    _require_absolute(V_d=V_d)
    return section.shear_stress_factor * V_d / section.area


def shear_reduction(z: float, height: float) -> float:
    """Factor that reduces the shear force of a load close to a support.

    NBR 7190-1:2022, 6.4.3. ``z`` goes from the theoretical support point to the
    load (INT-16). Only for loads that press the beam against the support, such as loads
    on the top face, and never for a notched section (INT-12).
    """
    _require_absolute(z=z)
    require_positive(height=height)
    return min(z / (2 * height), 1.0)


def notched_shear_stress(V_d: float, b: float, h: float, h1: float) -> float:
    """Shear stress at a notch of a rectangular beam. NBR 7190-1:2022, 6.4.4.

    ``h1`` is the height left at the notch. ``V_d`` is the full shear force,
    without the reduction of 6.4.3 (INT-12). Deeper notches, with h1 up to
    0.75 h, need bolts or a taper and are not covered.
    """
    _require_absolute(V_d=V_d)
    require_positive(b=b, h=h, h1=h1)
    if h1 > h:
        raise ValueError(f"h1 ({h1}) must not be greater than h ({h})")
    if h1 <= 0.75 * h:
        raise ValueError(
            f"h1 ({h1}) must be greater than 0.75 h ({0.75 * h}); "
            "NBR 7190-1:2022, 6.4.4, asks for bolts or a taper at deeper notches"
        )
    return 1.5 * V_d / (b * h1) * (h / h1)


def torsion_stress(T_d: float, section: Section) -> float:
    """Maximum shear stress from torsion, by elasticity. NBR 7190-1:2022, 6.4.5."""
    _require_absolute(T_d=T_d)
    return T_d / section.torsion_modulus


def shear(tau_d: float, fv_d: float) -> float:
    """Utilisation ratio in shear, safe up to 1.0. NBR 7190-1:2022, 6.4."""
    _require_absolute(tau_d=tau_d)
    require_positive(fv_d=fv_d)
    return tau_d / fv_d


def _require_absolute(**values: float) -> None:
    for name, value in values.items():
        if not (isfinite(value) and value >= 0):
            raise ValueError(f"{name} must be zero or a positive number, got {value}")
