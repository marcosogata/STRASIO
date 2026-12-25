"""Minimum dimensions and maximum lengths. NBR 7190-1:2022, 9.2.1 and 9.3."""

from dataclasses import dataclass

from strasio.core._validation import require_positive

MAX_LENGTH_COMPRESSION = 40
"""Effective length over the matching side, solid rectangles in compression. 9.3."""

MAX_LENGTH_TENSION = 50
"""The same limit for members in tension. 9.3."""


@dataclass(frozen=True)
class MinimumDimensions:
    area: float
    """mm2, of each component if the member is made of several."""
    thickness: float
    """mm."""


def minimum_dimensions(*, secondary: bool = False, multiple: bool = False) -> MinimumDimensions:
    """Smallest cross-section allowed. NBR 7190-1:2022, 9.2.1.

    Main members are, for example, beams and the longitudinal members of
    trusses. ``multiple`` is for members made of several components, and the
    values then apply to each component.
    """
    if multiple:
        return MinimumDimensions(1800, 18) if secondary else MinimumDimensions(3500, 25)
    return MinimumDimensions(1800, 25) if secondary else MinimumDimensions(5000, 50)


def length_ratio(effective_length: float, side: float) -> float:
    """Effective length over the side of the section in the same plane.

    NBR 7190-1:2022, 9.3. Compare it with ``MAX_LENGTH_COMPRESSION`` or
    ``MAX_LENGTH_TENSION``.
    """
    require_positive(effective_length=effective_length, side=side)
    return effective_length / side
