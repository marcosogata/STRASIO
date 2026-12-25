"""Outcome of a set of checks on one member."""

from dataclasses import dataclass
from enum import Enum


class Stage(Enum):
    """Part of the calculation that a step belongs to."""

    MEMBER = "member"
    """Section, lengths and stiffness."""
    LOADS = "loads"
    """Combination of actions and forces."""
    STRENGTH = "strength"
    CHECK = "check"
    """Stresses, deflections and the comparison with the limit."""


@dataclass(frozen=True)
class Quantity:
    symbol: str
    """Name used in the formulas, such as "M_xd"."""
    value: float
    unit: str = ""


@dataclass(frozen=True, kw_only=True)
class Step:
    """One line of a calculation: a formula and its result, or a given value."""

    name: str
    result: Quantity
    stage: Stage
    formula: str = ""
    """Arithmetic with the symbols of ``inputs``, in Python notation, such as
    "q_d * L**2 / 8". Empty for given values. Any consistent system of units
    gives the same result."""
    inputs: tuple[Quantity, ...] = ()
    clause: str = ""
    """Clause or table of the standard that gives the formula or the value."""
    subject: str = ""
    """Name of the action that the step refers to, if any."""


@dataclass(frozen=True, kw_only=True)
class Check:
    """One verification of a design standard."""

    name: str
    clause: str
    """Standard and clause, such as "NBR 7190-1:2022, 6.3.4"."""
    ratio: float
    """Utilisation: the check passes up to 1.0."""
    demand: float | None = None
    """Acting value. None when the check adds up several effects."""
    capacity: float | None = None
    """Resistance or limit that the demand is compared with."""
    unit: str = ""
    """Unit of demand and capacity."""
    combination: str = ""
    """Combination of actions that gives this result, if there are several."""
    factors: tuple[tuple[str, float], ...] = ()
    """The same combination as pairs of action name and factor."""
    steps: tuple[Step, ...] = ()
    """Calculation, from the given values to the ratio, which is the last step."""

    @property
    def passes(self) -> bool:
        return self.ratio <= 1


@dataclass(frozen=True)
class Report:
    """Every check made on a member, and what was left out."""

    checks: tuple[Check, ...]
    not_checked: tuple[str, ...]
    """What the engineer still has to verify."""

    def __post_init__(self) -> None:
        if not self.checks:
            raise ValueError("a report needs at least one check")

    @property
    def governing(self) -> Check:
        """The check with the highest utilisation."""
        return max(self.checks, key=lambda check: check.ratio)

    @property
    def passes(self) -> bool:
        """True if all the checks made pass. See also ``not_checked``."""
        return all(check.passes for check in self.checks)

    def __getitem__(self, name: str) -> Check:
        for check in self.checks:
            if check.name == name:
                return check
        raise KeyError(name)
