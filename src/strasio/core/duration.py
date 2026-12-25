"""Duration of an action, which changes the strength of timber."""

from enum import StrEnum


class LoadDuration(StrEnum):
    """Accumulated duration of the characteristic value of an action."""

    PERMANENT = "permanent"
    """More than ten years."""
    LONG = "long"
    """Six months to ten years."""
    MEDIUM = "medium"
    """One week to six months."""
    SHORT = "short"
    """Less than one week."""
    INSTANTANEOUS = "instantaneous"
    """Very short, such as wind gusts."""
