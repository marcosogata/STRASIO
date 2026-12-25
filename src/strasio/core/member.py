"""A straight member: section, material and lengths."""

from dataclasses import dataclass

from strasio.core._validation import require_positive
from strasio.core.material import Material
from strasio.core.section import Section


@dataclass(frozen=True, kw_only=True)
class Member:
    """Straight prismatic member, lengths in mm.

    Effective lengths left as None follow the member length, i.e. pinned at
    both ends. Read the resolved values from ``buckling_length_x`` and
    ``buckling_length_y``.
    """

    section: Section
    material: Material
    length: float
    effective_length_x: float | None = None
    """Buckling length for bending about x."""
    effective_length_y: float | None = None
    """Buckling length for bending about y."""

    def __post_init__(self) -> None:
        require_positive(length=self.length)
        for name in ("effective_length_x", "effective_length_y"):
            if getattr(self, name) is not None:
                require_positive(**{name: getattr(self, name)})

    @property
    def buckling_length_x(self) -> float:
        """Effective length for buckling about x, mm."""
        return self.length if self.effective_length_x is None else self.effective_length_x

    @property
    def buckling_length_y(self) -> float:
        """Effective length for buckling about y, mm."""
        return self.length if self.effective_length_y is None else self.effective_length_y

    @property
    def slenderness_x(self) -> float:
        """Slenderness for buckling about x."""
        return self.buckling_length_x / self.section.radius_x

    @property
    def slenderness_y(self) -> float:
        """Slenderness for buckling about y."""
        return self.buckling_length_y / self.section.radius_y
