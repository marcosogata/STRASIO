"""Actions and their factors. NBR 8681:2025, 5.1.4."""

from dataclasses import dataclass
from enum import Enum

from strasio.core.duration import LoadDuration


class PermanentType(Enum):
    """Direct permanent actions considered separately. NBR 8681:2025, Table 1.

    Values are the unfavourable factors for normal, special and exceptional
    combinations. The favourable factor is always 1.0.
    """

    STEEL_OR_EQUIPMENT = ("steel", 1.25, 1.15, 1.10)
    TIMBER_PRECAST_OR_INDUSTRIALISED = ("industrialised", 1.30, 1.20, 1.15)
    CAST_IN_PLACE = ("cast in place", 1.35, 1.25, 1.15)
    INDUSTRIALISED_WITH_SITE_ADDITIONS = ("site additions", 1.40, 1.30, 1.20)
    GENERAL_CONSTRUCTION = ("general", 1.50, 1.40, 1.30)

    @property
    def gamma_normal(self) -> float:
        return self.value[1]

    @property
    def gamma_special(self) -> float:
        return self.value[2]

    @property
    def gamma_exceptional(self) -> float:
        return self.value[3]


class VariableType(Enum):
    """Variable actions. NBR 8681:2025, Tables 4 and 6.

    Values are gamma for normal and special combinations, psi0, psi1 and psi2.
    """

    RESIDENTIAL = ("residential", 1.5, 1.3, 0.5, 0.4, 0.3)
    """Places without heavy fixed equipment or large crowds."""
    COMMERCIAL = ("commercial", 1.5, 1.3, 0.7, 0.6, 0.4)
    """Commercial, office and public buildings."""
    STORAGE_GARAGE_OR_ROOF = ("storage, garage or roof", 1.5, 1.3, 0.8, 0.7, 0.6)
    WIND = ("wind", 1.4, 1.2, 0.6, 0.3, 0.0)
    TEMPERATURE = ("temperature", 1.2, 1.0, 0.6, 0.5, 0.3)
    """Uniform variation of the ambient temperature."""
    FOOTBRIDGE = ("footbridge", 1.5, 1.3, 0.6, 0.4, 0.3)
    ROAD_BRIDGE = ("road bridge", 1.5, 1.3, 0.7, 0.5, 0.3)
    RAILWAY_BRIDGE = ("railway bridge", 1.5, 1.3, 1.0, 1.0, 0.6)
    CRANE_RUNWAY = ("crane runway", 1.5, 1.3, 1.0, 0.8, 0.5)
    SILO_OR_TANK = ("silo or tank", 1.5, 1.3, 1.0, 1.0, 1.0)

    @property
    def gamma_normal(self) -> float:
        return self.value[1]

    @property
    def gamma_special(self) -> float:
        return self.value[2]

    @property
    def psi0(self) -> float:
        return self.value[3]

    @property
    def psi1(self) -> float:
        return self.value[4]

    @property
    def psi2(self) -> float:
        return self.value[5]


@dataclass(frozen=True)
class PermanentAction:
    """Direct permanent action."""

    name: str
    type: PermanentType


@dataclass(frozen=True)
class VariableAction:
    """Variable action."""

    name: str
    type: VariableType
    duration: LoadDuration
    truncated: bool = False
    """True if a physical device limits the action, such as an overflow."""
    exclusive_group: str | None = None
    """Actions of the same group never act together, such as wind directions."""

    @property
    def gamma_normal(self) -> float:
        return 1.2 if self.truncated else self.type.gamma_normal

    @property
    def gamma_special(self) -> float:
        # A truncated temperature effect keeps its own lower factor.
        return min(1.1, self.type.gamma_special) if self.truncated else self.type.gamma_special


@dataclass(frozen=True)
class ExceptionalAction:
    """Exceptional action, such as an explosion or a vehicle impact."""

    name: str
    duration: LoadDuration = LoadDuration.INSTANTANEOUS
