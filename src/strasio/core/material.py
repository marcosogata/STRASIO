"""Elastic properties that structural analysis needs from any material."""

from dataclasses import dataclass

from strasio.core._validation import require_positive


@dataclass(frozen=True, kw_only=True)
class Material:
    """Linear elastic material. Design standards extend it with strengths."""

    name: str
    E: float
    """Mean modulus of elasticity along the member axis, MPa."""
    G: float
    """Mean shear modulus, MPa."""
    density: float
    """Mean density, used for self-weight, kg/m3."""

    def __post_init__(self) -> None:
        require_positive(E=self.E, G=self.G, density=self.density)
