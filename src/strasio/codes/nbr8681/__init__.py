"""Actions and combinations according to ABNT NBR 8681:2025."""

from strasio.codes.nbr8681.actions import (
    ExceptionalAction,
    PermanentAction,
    PermanentType,
    VariableAction,
    VariableType,
)
from strasio.codes.nbr8681.combinations import (
    Combination,
    CombinationType,
    service_frequent,
    service_quasi_permanent,
    service_rare,
    ultimate_exceptional,
    ultimate_normal,
    ultimate_special,
)

__all__ = [
    "Combination",
    "CombinationType",
    "ExceptionalAction",
    "PermanentAction",
    "PermanentType",
    "VariableAction",
    "VariableType",
    "service_frequent",
    "service_quasi_permanent",
    "service_rare",
    "ultimate_exceptional",
    "ultimate_normal",
    "ultimate_special",
]
