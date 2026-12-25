"""Numbers with the Brazilian format, and units.

The results may hold simple HTML, such as <sup>, which Qt draws.
"""

from enum import Enum
from math import isfinite

NO_BREAK = "\u00a0"
MINUS = "\u2212"


class System(Enum):
    """Units that people read. The program calculates in N and mm."""

    N_MM = "N, mm"
    KN_M = "kN, m"


# Unit of the program: (factor, text) in each system.
_UNITS = {
    System.N_MM: {
        "": (1, ""),
        "mm": (1, "mm"),
        "mm2": (1, "mm²"),
        "mm3": (1, "mm³"),
        "mm4": (1, "mm⁴"),
        "N": (1, "N"),
        "N mm": (1, "N·mm"),
        "N/mm": (1, "N/mm"),
        "MPa": (1, "MPa"),
        "mm/N": (1, "mm/N"),
        "kg/mm3": (1, "kg/mm³"),
        "N/kg": (1, "N/kg"),
    },
    System.KN_M: {
        "": (1, ""),
        "mm": (1e-3, "m"),
        "mm2": (1e-6, "m²"),
        "mm3": (1e-9, "m³"),
        "mm4": (1e-12, "m⁴"),
        "N": (1e-3, "kN"),
        "N mm": (1e-6, "kN·m"),
        "N/mm": (1, "kN/m"),
        "MPa": (1e3, "kPa"),
        "mm/N": (1, "m/kN"),
        "kg/mm3": (1e9, "kg/m³"),
        "N/kg": (1e-3, "kN/kg"),
    },
}


def convert(value: float, unit_name: str, system: System) -> float:
    """Value of the program expressed in the system."""
    return value * _UNITS[system][unit_name][0]


def unit(name: str, system: System = System.N_MM) -> str:
    return _UNITS[system][name][1]


def number(value: float, decimals: int | None = None) -> str:
    """Number with decimal comma and a space between thousands.

    With ``decimals``, always that many. Without it, four significant digits, no
    useless zeros, and powers of ten from one million on or below 0.001.
    """
    if not isfinite(value):
        raise ValueError(f"cannot write {value}")
    if decimals is not None:
        return _localise(f"{value:.{decimals}f}")
    if value == 0:
        return "0"
    mantissa, exponent = f"{value:.3e}".split("e")
    power = int(exponent)
    if -3 <= power < 6:
        # Whole numbers keep all their digits: 17 390, not 17 390 rounded to 17 400.
        places = max(3 - power, 0)
        return _localise(_trim(f"{value:.{places}f}"))
    raised = str(power).replace("-", MINUS)
    return f"{_localise(_trim(mantissa))}·10<sup>{raised}</sup>"


def quantity(value: float, unit_name: str, system: System = System.N_MM) -> str:
    """Number and unit, converted to the system."""
    text = number(convert(value, unit_name, system))
    name = unit(unit_name, system)
    return f"{text}{NO_BREAK}{name}" if name else text


def _trim(text: str) -> str:
    return text.rstrip("0").rstrip(".") if "." in text else text


def _localise(text: str) -> str:
    sign = MINUS if text.startswith("-") and float(text) != 0 else ""
    whole, _, fraction = text.lstrip("-").partition(".")
    groups = f"{int(whole):,}".replace(",", NO_BREAK)
    return sign + groups + (f",{fraction}" if fraction else "")
