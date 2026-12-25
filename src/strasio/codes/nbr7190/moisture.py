"""Moisture classes and correction of test results to 12 % moisture."""

from enum import IntEnum


class MoistureClass(IntEnum):
    """Moisture classes. NBR 7190-1:2022, 5.5, Table 1."""

    CLASS_1 = 1
    CLASS_2 = 2
    CLASS_3 = 3
    CLASS_4 = 4


def moisture_class(relative_humidity: float) -> MoistureClass:
    """Moisture class for the ambient relative humidity, in percent.

    NBR 7190-1:2022, 5.5, Table 1. Class 4 applies to humidity above 85 %
    during long periods.
    """
    if not 0 <= relative_humidity <= 100:
        raise ValueError(f"relative_humidity must be from 0 to 100 %, got {relative_humidity}")
    if relative_humidity <= 65:
        return MoistureClass.CLASS_1
    if relative_humidity <= 75:
        return MoistureClass.CLASS_2
    if relative_humidity <= 85:
        return MoistureClass.CLASS_3
    return MoistureClass.CLASS_4


def strength_at_12_percent(strength: float, moisture: float) -> float:
    """Strength measured at the given moisture (%), corrected to 12 %.

    NBR 7190-1:2022, 5.6.1.
    """
    _check_test_moisture(moisture)
    return strength * (1 + 3 * (moisture - 12) / 100)


def stiffness_at_12_percent(modulus: float, moisture: float) -> float:
    """Modulus of elasticity measured at the given moisture (%), corrected to 12 %.

    NBR 7190-1:2022, 5.6.1.
    """
    _check_test_moisture(moisture)
    return modulus * (1 + 2 * (moisture - 12) / 100)


def _check_test_moisture(moisture: float) -> None:
    # 5.6.1 covers tests between 10 % and 25 %.
    if not 10 <= moisture <= 25:
        raise ValueError(f"moisture must be from 10 to 25 %, got {moisture}")
