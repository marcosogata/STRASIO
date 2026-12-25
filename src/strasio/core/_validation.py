"""Input checks shared by the data classes."""

from math import isfinite


def require_positive(**values: float) -> None:
    """Raise ValueError if any value is zero, negative, infinite or NaN."""
    for name, value in values.items():
        if not (isfinite(value) and value > 0):
            raise ValueError(f"{name} must be a positive number, got {value}")
