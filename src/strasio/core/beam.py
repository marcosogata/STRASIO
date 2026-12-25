"""Results for a single-span beam under a uniform load.

Units: N, mm and MPa. A load of 1 kN/m equals 1 N/mm. Signs follow the load.
"""

from enum import Enum

from strasio.core.member import Member

GRAVITY = 9.81
"""m/s2."""


class Supports(Enum):
    """End conditions of a beam. A fixed end does not rotate at all."""

    PINNED_PINNED = "simply supported"
    CANTILEVER = "cantilever"
    FIXED_FIXED = "fixed at both ends"
    FIXED_PINNED = "fixed at one end and simply supported at the other"

    @property
    def has_fixed_end(self) -> bool:
        return self is not Supports.PINNED_PINNED

    @property
    def has_simple_support(self) -> bool:
        return self in (Supports.PINNED_PINNED, Supports.FIXED_PINNED)


# Largest moment and shear force: coefficients of q L^2 and q L. The largest
# moment of a beam with a fixed end is at that end. As in the usual tables, the
# moments leave out shear deformation, which would lower the moment at the fixed
# end of a FIXED_PINNED beam.
_MOMENT = {
    Supports.PINNED_PINNED: 1 / 8,
    Supports.CANTILEVER: 1 / 2,
    Supports.FIXED_FIXED: 1 / 12,
    Supports.FIXED_PINNED: 1 / 8,
}
_SHEAR = {
    Supports.PINNED_PINNED: 1 / 2,
    Supports.CANTILEVER: 1,
    Supports.FIXED_FIXED: 1 / 2,
    Supports.FIXED_PINNED: 5 / 8,
}


def self_weight(member: Member) -> float:
    """Weight per unit length, N/mm."""
    kg_per_mm = member.material.density * 1e-9 * member.section.area
    return kg_per_mm * GRAVITY


def max_moment(load: float, span: float, supports: Supports = Supports.PINNED_PINNED) -> float:
    """Largest bending moment, N mm. At midspan, or at the fixed end if there is one."""
    return _MOMENT[supports] * load * span**2


def max_shear(load: float, span: float, supports: Supports = Supports.PINNED_PINNED) -> float:
    """Largest shear force, N."""
    return _SHEAR[supports] * load * span


def simple_support_reaction(
    load: float, member: Member, supports: Supports = Supports.PINNED_PINNED
) -> float:
    """Reaction of a simple support, N. Includes the effect of shear deformation."""
    if supports is Supports.PINNED_PINNED:
        return load * member.length / 2
    if supports is not Supports.FIXED_PINNED:
        raise ValueError(f"a beam {supports.value} has no simple support")
    # The support cancels the deflection of the free end of a cantilever.
    bending, shear = _flexibilities(member)
    return load * member.length * (bending / 8 + shear / 2) / (bending / 3 + shear)


def max_deflection(
    load: float, member: Member, supports: Supports = Supports.PINNED_PINNED
) -> float:
    """Largest elastic deflection, with shear deformation, mm.

    The span is the length of the member and the load bends it about x.
    """
    bending, shear = _flexibilities(member)
    total = load * member.length
    if supports is Supports.PINNED_PINNED:
        return total * (5 / 384 * bending + shear / 8)
    if supports is Supports.CANTILEVER:
        return total * (bending / 8 + shear / 2)
    if supports is Supports.FIXED_FIXED:
        return total * (bending / 384 + shear / 8)
    x = propped_deflection_position(member)
    by_load = bending * x**2 * (6 - 4 * x + x**2) / 24 + shear * (x - x**2 / 2)
    by_reaction = bending * x**2 * (3 - x) / 6 + shear * x
    return total * by_load - simple_support_reaction(load, member, supports) * by_reaction


def propped_deflection_position(member: Member) -> float:
    """Where a FIXED_PINNED beam deflects the most: fraction of the span from the fixed end."""
    bending, shear = _flexibilities(member)
    reaction = simple_support_reaction(1, member, Supports.FIXED_PINNED) / member.length

    def slope(x: float) -> float:
        by_load = bending * x * (3 - 3 * x + x**2) / 6 + shear * (1 - x)
        by_reaction = bending * x * (2 - x) / 2 + shear
        return by_load - reaction * by_reaction

    # The slope is positive until the largest deflection and negative after it.
    low, high = 0.0, 1.0
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if slope(middle) > 0 else (low, middle)
    return low


def _flexibilities(member: Member) -> tuple[float, float]:
    """L^3 / (E I) and k L / (G A), mm/N."""
    section, material, span = member.section, member.material, member.length
    return (
        span**3 / (material.E * section.inertia_x),
        section.shear_deformation_factor * span / (material.G * section.area),
    )
