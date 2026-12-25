"""Portuguese texts and number formats, shared by the window and the PDF report."""

from strasio.text.formulas import formula, numbers, symbol
from strasio.text.portuguese import (
    action,
    check_name,
    clause,
    combination,
    omission,
    option,
    step_name,
)
from strasio.text.results import (
    demand_and_limit,
    governing,
    percentage,
    summary_steps,
    verdict,
)
from strasio.text.units import number, quantity, unit

__all__ = [
    "action",
    "check_name",
    "clause",
    "combination",
    "demand_and_limit",
    "formula",
    "governing",
    "number",
    "numbers",
    "omission",
    "option",
    "percentage",
    "quantity",
    "step_name",
    "summary_steps",
    "symbol",
    "unit",
    "verdict",
]
