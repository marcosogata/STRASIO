"""Closed-form results for a simply supported beam under a uniform load.

Units: N, mm and MPa. A load of 1 kN/m equals 1 N/mm. Signs follow the load.
"""

from strasio.core.member import Member

GRAVITY = 9.81
"""m/s2."""


def self_weight(member: Member) -> float:
    """Weight per unit length, N/mm."""
    kg_per_mm = member.material.density * 1e-9 * member.section.area
    return kg_per_mm * GRAVITY


def max_moment(load: float, span: float) -> float:
    """Bending moment at midspan, N mm."""
    return load * span**2 / 8


def max_shear(load: float, span: float) -> float:
    """Shear force at the supports, N."""
    return load * span / 2


def max_deflection(load: float, member: Member) -> float:
    """Elastic deflection at midspan, with shear deformation, mm.

    The span is the length of the member and the load bends it about x.
    """
    section, material, span = member.section, member.material, member.length
    bending = 5 * load * span**4 / (384 * material.E * section.inertia_x)
    shear = section.shear_deformation_factor * load * span**2 / (8 * material.G * section.area)
    return bending + shear
