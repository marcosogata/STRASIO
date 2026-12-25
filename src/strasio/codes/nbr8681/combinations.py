"""Combinations of actions. NBR 8681:2025, 5.1.3 and 5.1.5.

Each function lists every combination that can govern: each permanent action
with its unfavourable and favourable factors, each variable action as the
leading one, and the other variable actions present or absent. The factors do
not depend on the structure, so the same list serves every member. The most
severe result is the maximum or minimum over the list.
"""

from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from itertools import combinations, product

from strasio.codes.nbr8681.actions import ExceptionalAction, PermanentAction, VariableAction
from strasio.core.duration import LoadDuration

_FAVOURABLE = 1.0


class CombinationType(StrEnum):
    ULTIMATE_NORMAL = "ultimate normal"
    ULTIMATE_SPECIAL = "ultimate special"
    ULTIMATE_EXCEPTIONAL = "ultimate exceptional"
    SERVICE_QUASI_PERMANENT = "service quasi-permanent"
    SERVICE_FREQUENT = "service frequent"
    SERVICE_RARE = "service rare"


@dataclass(frozen=True)
class Combination:
    """Factors that multiply the characteristic value of each action."""

    type: CombinationType
    factors: tuple[tuple[str, float], ...]
    """Pairs of action name and factor. Absent actions are not listed."""
    duration: LoadDuration
    """Duration of the leading action, which sets kmod1 in timber.

    NBR 7190-1:2022, 5.8.4.1. Permanent when there is no variable action.
    """

    def effect(self, effects: Mapping[str, float]) -> float:
        """Combined effect from the characteristic effect of each action.

        ``effects`` holds, for example, the axial force that each action causes
        in a member. Signs matter.
        """
        return sum(factor * effects[name] for name, factor in self.factors)

    def __str__(self) -> str:
        return " + ".join(f"{factor:.2f} {name}" for name, factor in self.factors)


def ultimate_normal(
    permanent: Sequence[PermanentAction],
    variable: Sequence[VariableAction] = (),
    *,
    grouped_permanent: bool = False,
) -> list[Combination]:
    """Ultimate combinations for normal use. NBR 8681:2025, 5.1.3.1.

    ``grouped_permanent`` uses the single factor of Table 2 for all permanent
    actions, instead of Table 1.
    """
    _check_names(permanent, variable)
    return _build(
        CombinationType.ULTIMATE_NORMAL,
        _permanent_sets(permanent, lambda a: a.type.gamma_normal, 1.35, grouped_permanent),
        variable,
        leading=lambda a: a.gamma_normal,
        accompanying=lambda a: a.gamma_normal * a.type.psi0,
    )


def ultimate_special(
    permanent: Sequence[PermanentAction],
    special: VariableAction,
    variable: Sequence[VariableAction] = (),
    *,
    very_short: bool = False,
    grouped_permanent: bool = False,
) -> list[Combination]:
    """Special or construction ultimate combinations. NBR 8681:2025, 5.1.3.2.

    ``very_short`` allows psi2 instead of psi0 for the other variable actions,
    when the special action lasts for a very short time.
    """
    _check_names(permanent, [special, *variable])
    return _build(
        CombinationType.ULTIMATE_SPECIAL,
        _permanent_sets(permanent, lambda a: a.type.gamma_special, 1.25, grouped_permanent),
        [special, *variable],
        leading=lambda a: a.gamma_special,
        accompanying=lambda a: a.gamma_special * (a.type.psi2 if very_short else a.type.psi0),
        leaders=[special],
    )


def ultimate_exceptional(
    permanent: Sequence[PermanentAction],
    exceptional: ExceptionalAction,
    variable: Sequence[VariableAction] = (),
    *,
    very_short: bool = False,
    grouped_permanent: bool = False,
) -> list[Combination]:
    """Exceptional ultimate combinations. NBR 8681:2025, 5.1.3.3.

    ``very_short`` allows psi2 instead of psi0 for the variable actions, when
    the exceptional action lasts for a very short time.
    """
    _check_names(permanent, [exceptional, *variable])
    permanent_sets = _permanent_sets(
        permanent, lambda a: a.type.gamma_exceptional, 1.15, grouped_permanent
    )
    # All variable factors are 1.0 (Table 4 and 5.1.4.3).
    return _unique(
        Combination(
            CombinationType.ULTIMATE_EXCEPTIONAL,
            _present(
                (*fixed, (exceptional.name, 1.0))
                + tuple((a.name, a.type.psi2 if very_short else a.type.psi0) for a in others)
            ),
            exceptional.duration,
        )
        for fixed in permanent_sets
        for others in _compatible_subsets(variable)
    )


def service_quasi_permanent(
    permanent: Sequence[PermanentAction], variable: Sequence[VariableAction] = ()
) -> list[Combination]:
    """Quasi-permanent service combinations. NBR 8681:2025, 5.1.5.2."""
    return _service(
        CombinationType.SERVICE_QUASI_PERMANENT,
        permanent,
        variable,
        leading=lambda a: a.type.psi2,
        accompanying=lambda a: a.type.psi2,
    )


def service_frequent(
    permanent: Sequence[PermanentAction], variable: Sequence[VariableAction] = ()
) -> list[Combination]:
    """Frequent service combinations. NBR 8681:2025, 5.1.5.3."""
    return _service(
        CombinationType.SERVICE_FREQUENT,
        permanent,
        variable,
        leading=lambda a: a.type.psi1,
        accompanying=lambda a: a.type.psi2,
    )


def service_rare(
    permanent: Sequence[PermanentAction], variable: Sequence[VariableAction] = ()
) -> list[Combination]:
    """Rare service combinations. NBR 8681:2025, 5.1.5.4."""
    return _service(
        CombinationType.SERVICE_RARE,
        permanent,
        variable,
        leading=lambda a: 1.0,
        accompanying=lambda a: a.type.psi1,
    )


type _Factors = tuple[tuple[str, float], ...]
type _Factor = Callable[[VariableAction], float]


def _service(
    type_: CombinationType,
    permanent: Sequence[PermanentAction],
    variable: Sequence[VariableAction],
    leading: _Factor,
    accompanying: _Factor,
) -> list[Combination]:
    _check_names(permanent, variable)
    permanent_set = tuple((action.name, 1.0) for action in permanent)
    return _build(type_, [permanent_set], variable, leading, accompanying)


def _build(
    type_: CombinationType,
    permanent_sets: Sequence[_Factors],
    variable: Sequence[VariableAction],
    leading: _Factor,
    accompanying: _Factor,
    leaders: Sequence[VariableAction] | None = None,
) -> list[Combination]:
    result = [
        Combination(type_, fixed, LoadDuration.PERMANENT) for fixed in permanent_sets if fixed
    ]
    for fixed, leader in product(permanent_sets, variable if leaders is None else leaders):
        others = [action for action in variable if _can_act_together(leader, action)]
        for subset in _compatible_subsets(others):
            factors = (
                *fixed,
                (leader.name, leading(leader)),
                *((action.name, accompanying(action)) for action in subset),
            )
            result.append(Combination(type_, _present(factors), leader.duration))
    return _unique(result)


def _permanent_sets(
    permanent: Sequence[PermanentAction],
    gamma: Callable[[PermanentAction], float],
    grouped_gamma: float,
    grouped: bool,
) -> list[_Factors]:
    names = [action.name for action in permanent]
    if grouped:
        choices: Iterable[tuple[float, ...]] = (
            (factor,) * len(names) for factor in (grouped_gamma, _FAVOURABLE)
        )
    else:
        choices = product(*((gamma(action), _FAVOURABLE) for action in permanent))
    return list(dict.fromkeys(tuple(zip(names, factors, strict=True)) for factors in choices))


def _can_act_together(a: VariableAction, b: VariableAction) -> bool:
    if a.name == b.name:
        return False
    return a.exclusive_group is None or a.exclusive_group != b.exclusive_group


def _compatible_subsets(
    actions: Sequence[VariableAction],
) -> Iterator[tuple[VariableAction, ...]]:
    """Every subset, the empty one included, whose actions can act together."""
    for size in range(len(actions) + 1):
        for subset in combinations(actions, size):
            if all(_can_act_together(a, b) for a, b in combinations(subset, 2)):
                yield subset


def _present(factors: _Factors) -> _Factors:
    return tuple((name, factor) for name, factor in factors if factor != 0)


def _unique(items: Iterable[Combination]) -> list[Combination]:
    return list(dict.fromkeys(items))


def _check_names(permanent: Sequence, others: Sequence) -> None:
    names = [action.name for action in (*permanent, *others)]
    if not names:
        raise ValueError("at least one action is required")
    repeated = {name for name in names if names.count(name) > 1}
    if repeated:
        raise ValueError(f"repeated action names: {', '.join(sorted(repeated))}")
