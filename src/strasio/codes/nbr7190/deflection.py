"""Deflections and their limits. NBR 7190-1:2022, 8.1 and 8.2."""

from dataclasses import dataclass

from strasio.codes.nbr7190.moisture import MoistureClass
from strasio.core._validation import require_positive

# NBR 7190-1:2022, Table 20, first row: sawn and round timber, glulam, CLT and LVL.
_CREEP = {
    MoistureClass.CLASS_1: 0.6,
    MoistureClass.CLASS_2: 0.8,
    MoistureClass.CLASS_3: 0.8,
    MoistureClass.CLASS_4: 2.0,
}


def creep_factor(moisture: MoistureClass | int) -> float:
    """Creep coefficient of sawn and round timber. NBR 7190-1:2022, 8.1, Table 20."""
    return _CREEP[MoistureClass(moisture)]


def final_deflection(quasi_permanent: float, moisture: MoistureClass | int) -> float:
    """Final deflection, creep included, before deducting any camber.

    NBR 7190-1:2022, 8.1. ``quasi_permanent`` is the elastic deflection of the
    quasi-permanent combination: permanent actions plus psi2 times each
    variable action. The standard also applies psi2 to the elastic part of the
    variable actions, so the final deflection can be smaller than the
    instantaneous one.
    """
    return quasi_permanent * (1 + creep_factor(moisture))


@dataclass(frozen=True, kw_only=True)
class DeflectionLimits:
    """Span divided by the largest deflection allowed.

    NBR 7190-1:2022, 8.2, Table 21, gives ranges. The defaults are their
    strictest ends for simply supported and continuous beams (INT-08).
    """

    instantaneous: float = 500
    final: float = 300
    net_final: float = 350
    """Final deflection minus camber."""

    def __post_init__(self) -> None:
        require_positive(
            instantaneous=self.instantaneous, final=self.final, net_final=self.net_final
        )


SPAN_LIMITS = DeflectionLimits()
"""Simply supported and continuous beams, strictest values of Table 21.

Also used for a single span with one or two fixed ends (INT-18).
"""

CANTILEVER_LIMITS = DeflectionLimits(instantaneous=250, final=150, net_final=175)
"""Cantilevers, strictest values of Table 21."""


LOOSE_SPAN_LIMITS = DeflectionLimits(instantaneous=300, final=150, net_final=250)
"""Loosest values of Table 21 for the beams of ``SPAN_LIMITS``."""

LOOSE_CANTILEVER_LIMITS = DeflectionLimits(instantaneous=150, final=75, net_final=125)
"""Loosest values of Table 21 for cantilevers."""


def brittle_finishes_limit(span: float, *, cantilever: bool = False) -> float:
    """Largest deflection from variable actions alone, mm. NBR 7190-1:2022, 8.2.

    For beams connected to brittle materials, such as ceilings, floors and
    partitions, whose cracking cannot be avoided by detailing.
    """
    require_positive(span=span)
    return min(span / (250 if cantilever else 500), 15)


def max_camber(permanent_deflection: float) -> float:
    """Largest camber allowed, mm. NBR 7190-1:2022, 8.2.

    ``permanent_deflection`` is the instantaneous deflection from the
    permanent actions.
    """
    require_positive(permanent_deflection=permanent_deflection)
    return 2 / 3 * permanent_deflection
