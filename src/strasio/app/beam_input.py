"""Data of the beam dialog, in the units of the screen. Does not depend on Qt."""

from dataclasses import dataclass, field

from strasio.codes.nbr7190 import (
    CLEAR_WOOD_CLASSES,
    STRUCTURAL_CLASSES,
    Timber,
    clear_wood_class,
    structural_class,
)
from strasio.codes.nbr7190.deflection import (
    CANTILEVER_LIMITS,
    SPAN_LIMITS,
    DeflectionLimits,
    max_camber,
)
from strasio.codes.nbr8681 import PermanentAction, PermanentType, VariableAction, VariableType
from strasio.core import CircularSection, LoadDuration, Member, RectangularSection, Supports
from strasio.core.beam import max_deflection, self_weight
from strasio.core.report import Report
from strasio.quick_check import check_beam
from strasio.quick_check.timber import SELF_WEIGHT
from strasio.text import number

TIMBERS: dict[str, Timber] = {
    **{name: structural_class(name) for name in STRUCTURAL_CLASSES},
    **{f"{name}, Tabela 2": clear_wood_class(name) for name in CLEAR_WOOD_CLASSES},
}
"""Timber classes by the name on the screen. Table 3 unless the name says otherwise."""

# Loosest values of NBR 7190-1:2022, Table 21, for beams and cantilevers.
_LOOSE_SPAN = DeflectionLimits(instantaneous=300, final=150, net_final=250)
_LOOSE_CANTILEVER = DeflectionLimits(instantaneous=150, final=75, net_final=125)


class InputError(ValueError):
    """Problem in the data, in Portuguese, to show to the user."""


@dataclass
class LoadInput:
    name: str
    value: float
    """kN/m, positive downwards."""
    type: PermanentType | VariableType
    duration: LoadDuration = LoadDuration.LONG
    """Only for variable loads."""

    @property
    def permanent(self) -> bool:
        return isinstance(self.type, PermanentType)

    def action(self) -> PermanentAction | VariableAction:
        if isinstance(self.type, PermanentType):
            return PermanentAction(self.name, self.type)
        return VariableAction(self.name, self.type, self.duration)


@dataclass
class BeamInput:
    name: str = "V1"
    supports: Supports = Supports.PINNED_PINNED
    circular: bool = False
    width: float = 15
    """cm, or the diameter of a circular section."""
    height: float = 40
    """cm"""
    span: float = 5
    """m"""
    timber: str = "C24"
    moisture: int = 1
    loads: list[LoadInput] = field(default_factory=list)
    grouped_permanent: bool = False
    bearing: float | None = None
    """cm"""
    bracing: float | None = None
    """m, the whole span if None."""
    camber: float = 0
    """mm"""
    loose_limits: bool = False
    free_end_braced: bool = False

    def member(self) -> Member:
        size = 10 * self.width
        section = (
            CircularSection(size) if self.circular else RectangularSection(size, 10 * self.height)
        )
        return Member(section=section, material=TIMBERS[self.timber], length=1000 * self.span)

    @property
    def self_weight(self) -> float:
        """kN/m"""
        return self_weight(self.member())

    @property
    def limits(self) -> DeflectionLimits:
        if self.supports is Supports.CANTILEVER:
            return _LOOSE_CANTILEVER if self.loose_limits else CANTILEVER_LIMITS
        return _LOOSE_SPAN if self.loose_limits else SPAN_LIMITS

    @property
    def accepts_bearing(self) -> bool:
        return self.supports.has_simple_support and not self.circular

    def report(self) -> Report:
        """Result of ``check_beam``. Raises ``InputError`` when the data do not make sense."""
        self._validate()
        bracing = None if self.bracing is None else 1000 * self.bracing
        has_bearing = self.bearing is not None and self.accepts_bearing
        try:
            return check_beam(
                self.member(),
                {load.action(): load.value for load in self.loads},
                self.moisture,
                supports=self.supports,
                free_end_braced=self.free_end_braced and self.supports is Supports.CANTILEVER,
                grouped_permanent=self.grouped_permanent,
                unbraced_length=bracing,
                unbraced_length_uplift=bracing,
                bearing_length=10 * self.bearing if has_bearing else None,
                camber=self.camber,
                limits=self.limits,
            )
        except ValueError as error:
            raise InputError(f"Não foi possível verificar: {error}") from error

    def _validate(self) -> None:
        names = [load.name for load in self.loads]
        if SELF_WEIGHT.name in names or "Peso próprio" in names:
            raise InputError("O peso próprio já entra na conta. Dê outro nome à carga.")
        repeated = {name for name in names if names.count(name) > 1}
        if repeated:
            raise InputError(f"Há mais de uma carga com o nome {min(repeated)}.")
        if self.bracing is not None and self.bracing > self.span:
            raise InputError("A distância entre travas não pode ser maior que o vão.")
        if self.bearing is not None and self.accepts_bearing:
            if 10 * self.bearing > 1000 * self.span / 2:
                raise InputError("O comprimento do apoio não pode passar da metade do vão.")
        if self.camber:
            permanent = self.self_weight + sum(load.value for load in self.loads if load.permanent)
            largest = 0.0
            if permanent > 0:
                deflection = max_deflection(permanent, self.member(), self.supports)
                largest = max_camber(deflection)
            if self.camber > largest:
                raise InputError(f"A contraflecha pode ser de até {number(largest, 1)} mm (8.2).")
