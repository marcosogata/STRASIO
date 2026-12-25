"""Section strength under normal stresses. NBR 7190-1:2022, 6.3.

Every function returns utilisation ratios: the member is safe up to 1.0.
Stresses are absolute values in MPa. Stability is a separate check (6.5).

If the grain is inclined more than 6 degrees, the caller must reduce ft0,d,
fc0,d and fm,d with ``grain.strength_at_angle`` before using these functions
(6.3.2 to 6.3.7).
"""

from strasio.core._validation import require_positive
from strasio.core.section import RectangularSection, Section


def bending_reduction(section: Section) -> float:
    """Factor kM for biaxial bending. NBR 7190-1:2022, 6.3.5."""
    return 0.7 if isinstance(section, RectangularSection) else 1.0


def theoretical_span(support_axis_distance: float, clear_span: float, height: float) -> float:
    """Design span of a member in bending, mm. NBR 7190-1:2022, 6.3.4.

    ``height`` is the depth of the section at midspan.
    """
    require_positive(
        support_axis_distance=support_axis_distance, clear_span=clear_span, height=height
    )
    if support_axis_distance < clear_span:
        raise ValueError(
            f"support_axis_distance ({support_axis_distance}) must not be smaller than "
            f"clear_span ({clear_span})"
        )
    return min(support_axis_distance, clear_span + min(height, 100))


def tension(sigma_t: float, ft0_d: float) -> float:
    """Axial tension on the net area. NBR 7190-1:2022, 6.3.2."""
    _check(sigma_t, ft0_d=ft0_d)
    return sigma_t / ft0_d


def compression(sigma_c: float, fc_d: float) -> float:
    """Compression parallel or perpendicular to the grain. NBR 7190-1:2022, 6.3.3.

    Parallel to the grain, the stress refers to the net area.
    """
    _check(sigma_c, fc_d=fc_d)
    return sigma_c / fc_d


def bending(sigma_x: float, sigma_y: float, fm_d: float, k_m: float) -> tuple[float, float]:
    """Both equations of uniaxial or biaxial bending. NBR 7190-1:2022, 6.3.4 and 6.3.5."""
    _check(sigma_x, sigma_y, fm_d=fm_d)
    if k_m not in (0.7, 1.0):
        raise ValueError(f"k_m must be 0.7 or 1.0, from bending_reduction, got {k_m}")
    x, y = sigma_x / fm_d, sigma_y / fm_d
    return x + k_m * y, k_m * x + y


def bending_and_tension(
    sigma_t: float, sigma_x: float, sigma_y: float, ft0_d: float, fm_d: float, k_m: float
) -> tuple[float, float]:
    """Both equations of bending with axial tension. NBR 7190-1:2022, 6.3.6."""
    axial = tension(sigma_t, ft0_d)
    first, second = bending(sigma_x, sigma_y, fm_d, k_m)
    return axial + first, axial + second


def bending_and_compression(
    sigma_c: float, sigma_x: float, sigma_y: float, fc0_d: float, fm_d: float, k_m: float
) -> tuple[float, float]:
    """Both equations of bending with axial compression. NBR 7190-1:2022, 6.3.7.

    The axial term is squared, so these ratios do not grow in proportion to
    the load.
    """
    axial = compression(sigma_c, fc0_d) ** 2
    first, second = bending(sigma_x, sigma_y, fm_d, k_m)
    return axial + first, axial + second


def _check(*stresses: float, **strengths: float) -> None:
    require_positive(**strengths)
    if not all(stress >= 0 for stress in stresses):
        raise ValueError(f"stresses must be absolute values, got {stresses}")
