"""Outcome of a set of checks on one member."""

from dataclasses import dataclass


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
