"""A straight member: section, material and lengths."""

from dataclasses import dataclass

from strasio.core._validation import require_positive
from strasio.core.material import Material
from strasio.core.section import Section


@dataclass(frozen=True, kw_only=True)
class Member:
    """Straight prismatic member, lengths in mm.

    Effective lengths default to the member length, i.e. pinned at both ends.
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
            if getattr(self, name) is None:
                object.__setattr__(self, name, self.length)
            require_positive(**{name: getattr(self, name)})

    @property
    def slenderness_x(self) -> float:
        """Slenderness for buckling about x."""
        return self.effective_length_x / self.section.radius_x

    @property
    def slenderness_y(self) -> float:
        """Slenderness for buckling about y."""
        return self.effective_length_y / self.section.radius_y
