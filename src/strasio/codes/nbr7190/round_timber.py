"""Tapered round members. NBR 7190-1:2022, 6.2.7 and 9.7."""

from strasio.core._validation import require_positive


def equivalent_diameter(d_min: float, d_max: float) -> float:
    """Diameter of the uniform circular section that replaces a tapered log, mm.

    It is the diameter at one third of the length from the thin end, limited to
    1.5 times the thin end.
    """
    require_positive(d_min=d_min, d_max=d_max)
    if d_max < d_min:
        raise ValueError(f"d_max ({d_max}) must not be smaller than d_min ({d_min})")
    return min(d_min + (d_max - d_min) / 3, 1.5 * d_min)
