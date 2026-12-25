"""Cross-section geometry.

Axes x and y lie in the section plane and z runs along the member, as in
NBR 7190-1:2022, 6.3.1. Bending about x is the usual vertical bending: it uses
the height h, measured along y.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from math import cosh, pi, sqrt, tanh

from strasio.core._validation import require_positive


class Section(ABC):
    """Doubly symmetric cross-section."""

    @property
    @abstractmethod
    def width(self) -> float:
        """Overall size along x, mm."""

    @property
    @abstractmethod
    def height(self) -> float:
        """Overall size along y, mm."""

    @property
    @abstractmethod
    def area(self) -> float:
        """Gross area, mm2."""

    @property
    @abstractmethod
    def inertia_x(self) -> float:
        """Second moment of area about x, mm4."""

    @property
    @abstractmethod
    def inertia_y(self) -> float:
        """Second moment of area about y, mm4."""

    @property
    @abstractmethod
    def shear_stress_factor(self) -> float:
        """Maximum over mean shear stress, V S / (b I) divided by V / A."""

    @property
    @abstractmethod
    def shear_deformation_factor(self) -> float:
        """Factor that divides the area in shear deflections, by energy."""

    @property
    @abstractmethod
    def torsion_modulus(self) -> float:
        """Torque divided by the maximum elastic shear stress it causes, mm3."""

    @property
    def modulus_x(self) -> float:
        """Elastic section modulus for bending about x, mm3."""
        return self.inertia_x / (self.height / 2)

    @property
    def modulus_y(self) -> float:
        """Elastic section modulus for bending about y, mm3."""
        return self.inertia_y / (self.width / 2)

    @property
    def radius_x(self) -> float:
        """Radius of gyration about x, mm."""
        return sqrt(self.inertia_x / self.area)

    @property
    def radius_y(self) -> float:
        """Radius of gyration about y, mm."""
        return sqrt(self.inertia_y / self.area)


@dataclass(frozen=True)
class RectangularSection(Section):
    """Solid rectangle of width b (along x) and height h (along y), mm."""

    b: float
    h: float

    def __post_init__(self) -> None:
        require_positive(b=self.b, h=self.h)

    @property
    def width(self) -> float:
        return self.b

    @property
    def height(self) -> float:
        return self.h

    @property
    def area(self) -> float:
        return self.b * self.h

    @property
    def inertia_x(self) -> float:
        return self.b * self.h**3 / 12

    @property
    def inertia_y(self) -> float:
        return self.h * self.b**3 / 12

    @property
    def shear_stress_factor(self) -> float:
        return 1.5

    @property
    def shear_deformation_factor(self) -> float:
        return 6 / 5

    @property
    def torsion_modulus(self) -> float:
        """Saint-Venant solution. The largest stress is at the middle of the long side."""
        short, long = sorted((self.b, self.h))
        n = long / short
        odd = range(1, 40, 2)
        constant = (1 - 192 / (pi**5 * n) * sum(tanh(k * pi * n / 2) / k**5 for k in odd)) / 3
        # cosh overflows for very long sections, where the term is zero anyway.
        terms = (1 / (k**2 * cosh(k * pi * n / 2)) for k in odd if k * n < 400)
        peak = 1 - 8 / pi**2 * sum(terms)
        return constant / peak * short**2 * long


@dataclass(frozen=True)
class CircularSection(Section):
    """Solid circle of diameter d, mm."""

    d: float

    def __post_init__(self) -> None:
        require_positive(d=self.d)

    @property
    def width(self) -> float:
        return self.d

    @property
    def height(self) -> float:
        return self.d

    @property
    def area(self) -> float:
        return pi * self.d**2 / 4

    @property
    def inertia_x(self) -> float:
        return pi * self.d**4 / 64

    @property
    def inertia_y(self) -> float:
        return self.inertia_x

    @property
    def shear_stress_factor(self) -> float:
        return 4 / 3

    @property
    def shear_deformation_factor(self) -> float:
        return 10 / 9

    @property
    def torsion_modulus(self) -> float:
        return pi * self.d**3 / 16
