"""Calculation shown beside each check of ``strasio.quick_check``.

The checks come from the functions of ``strasio.codes``. This module writes the
same calculation as a list of formulas for people to read. It evaluates the
formulas by itself, and the tests compare the last result with the check.
"""

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from math import pi, sqrt

from strasio.codes.nbr7190 import deflection, detailing, normal_stress, stability
from strasio.codes.nbr7190.design_values import (
    GAMMA_NORMAL,
    GAMMA_SHEAR,
    design_values,
    kmod_factors,
)
from strasio.codes.nbr7190.moisture import MoistureClass
from strasio.codes.nbr7190.timber import Timber, WoodType
from strasio.codes.nbr8681 import Combination
from strasio.core.beam import GRAVITY, Supports, propped_deflection_position
from strasio.core.duration import LoadDuration
from strasio.core.member import Member
from strasio.core.report import Quantity, Stage, Step
from strasio.core.section import RectangularSection

# A name that is not part of a number, such as the "e" of 1e-05.
_SYMBOL = re.compile(r"(?<![\w.])[A-Za-z_]\w*")

_FUNCTIONS = {"abs": abs, "max": max, "min": min, "pi": pi, "sqrt": sqrt}
_FORCE_NAMES = {
    "N": ("axial force", "N"),
    "Mx": ("moment about x", "N mm"),
    "My": ("moment about y", "N mm"),
    "Vx": ("shear force along x", "N"),
    "Vy": ("shear force along y", "N"),
    "T": ("torque", "N mm"),
}
_SYMBOLS = {"N": "N_", "Mx": "M_x", "My": "M_y", "Vx": "V_x", "Vy": "V_y", "T": "T_"}

_BEAM_MOMENT = {
    Supports.PINNED_PINNED: "q_d * L**2 / 8",
    Supports.CANTILEVER: "q_d * L**2 / 2",
    Supports.FIXED_FIXED: "q_d * L**2 / 12",
    Supports.FIXED_PINNED: "q_d * L**2 / 8",
}
_BEAM_SHEAR = {
    Supports.PINNED_PINNED: "q_d * L / 2",
    Supports.CANTILEVER: "q_d * L",
    Supports.FIXED_FIXED: "q_d * L / 2",
    Supports.FIXED_PINNED: "5 * q_d * L / 8",
}
_BEAM_DEFLECTION = {
    Supports.PINNED_PINNED: ("5 * {q} * L**4 / (384 * E * I_x)", "k_s * {q} * L**2 / (8 * G * A)"),
    Supports.CANTILEVER: ("{q} * L**4 / (8 * E * I_x)", "k_s * {q} * L**2 / (2 * G * A)"),
    Supports.FIXED_FIXED: ("{q} * L**4 / (384 * E * I_x)", "k_s * {q} * L**2 / (8 * G * A)"),
}
_PROPPED_REACTION = "{q} * L * (a_M / 8 + a_V / 2) / (a_M / 3 + a_V)"
_PROPPED_DEFLECTION = (
    "{q} * L * (a_M * x_r**2 * (6 - 4 * x_r + x_r**2) / 24 + a_V * (x_r - x_r**2 / 2))"
    " - R * (a_M * x_r**2 * (3 - x_r) / 6 + a_V * x_r)"
)


@dataclass(frozen=True, kw_only=True)
class BeamContext:
    """What ``check_beam`` knows besides the member."""

    supports: Supports
    loads: Mapping[str, float]
    """Characteristic load of each action, N/mm."""
    variable: frozenset[str]
    """Names of the variable actions."""
    self_weight: str | None
    """Name of the self-weight, if the program calculated it."""
    limits: deflection.DeflectionLimits
    camber: float
    bearing_length: float | None


@dataclass(frozen=True, kw_only=True)
class Context:
    """Everything that led to a check."""

    member: Member
    moisture: MoistureClass | int
    duration: LoadDuration
    forces: Mapping[str, float]
    """Design value of each component, N and N mm. Empty for deflections."""
    net_area: float
    unbraced_length: float
    secondary: bool
    combination: Combination | None = None
    effects: Mapping[str, Mapping[str, float]] | None = None
    """Characteristic value of each component by action, in ``check_actions``."""
    beam: BeamContext | None = None


def steps_of(check_name: str, context: Context) -> tuple[Step, ...]:
    """Steps that lead to the ratio of a check."""
    sheet = _Sheet(context)
    _WRITERS[check_name](sheet)
    return tuple(sheet.steps)


class _Sheet:
    """Writes the steps in order. A symbol is only written once."""

    def __init__(self, context: Context) -> None:
        self.context = context
        self.steps: list[Step] = []
        self.known: dict[str, Quantity] = {}

    # Writing

    def give(self, stage: Stage, name: str, symbol: str, value: float, unit: str = "", **extra):
        """A value that comes from the input or from a table."""
        if symbol not in self.known:
            self._add(Step(name=name, result=Quantity(symbol, value, unit), stage=stage, **extra))

    def calculate(
        self, stage: Stage, name: str, symbol: str, formula: str, unit: str = "", **extra
    ) -> float:
        """A value that comes from a formula with the symbols already written."""
        if symbol not in self.known:
            names = dict.fromkeys(_SYMBOL.findall(formula))
            inputs = tuple(self.known[name] for name in names if name not in _FUNCTIONS)
            values = _FUNCTIONS | {quantity.symbol: quantity.value for quantity in inputs}
            # The formulas are written in this module and never contain user input.
            value = eval(formula, {"__builtins__": {}}, values)
            result = Quantity(symbol, value, unit)
            self._add(
                Step(name=name, result=result, stage=stage, formula=formula, inputs=inputs, **extra)
            )
        return self.known[symbol].value

    def _add(self, step: Step) -> None:
        self.known[step.result.symbol] = step.result
        self.steps.append(step)

    def ratio(self, formula: str, clause: str) -> None:
        self.calculate(Stage.CHECK, "utilisation", "ratio", formula, clause=clause)

    # Member

    def sides(self) -> None:
        section = self.context.member.section
        if isinstance(section, RectangularSection):
            self.give(Stage.MEMBER, "width", "b", section.b, "mm")
            self.give(Stage.MEMBER, "height", "h", section.h, "mm")
        else:
            self.give(Stage.MEMBER, "diameter", "d", section.width, "mm")

    def _section(self, name: str, symbol: str, rectangle: str, circle: str, unit: str) -> None:
        self.sides()
        rectangular = isinstance(self.context.member.section, RectangularSection)
        self.calculate(Stage.MEMBER, name, symbol, rectangle if rectangular else circle, unit)

    def area(self) -> None:
        self._section("area", "A", "b * h", "pi * d**2 / 4", "mm2")

    def inertia(self, axis: str) -> None:
        rectangle = "b * h**3 / 12" if axis == "x" else "h * b**3 / 12"
        name = f"second moment of area about {axis}"
        self._section(name, f"I_{axis}", rectangle, "pi * d**4 / 64", "mm4")

    def modulus(self, axis: str) -> None:
        rectangle = "b * h**2 / 6" if axis == "x" else "h * b**2 / 6"
        name = f"section modulus about {axis}"
        self._section(name, f"W_{axis}", rectangle, "pi * d**3 / 32", "mm3")

    def net_area(self) -> str:
        """Symbol of the area that resists the axial force."""
        self.area()
        if self.context.net_area == self.context.member.section.area:
            return "A"
        self.give(Stage.MEMBER, "net area", "A_net", self.context.net_area, "mm2")
        return "A_net"

    def span(self) -> None:
        self.give(Stage.MEMBER, "span", "L", self.context.member.length, "mm")

    def slenderness(self, axis: str) -> None:
        member = self.context.member
        length = member.buckling_length_x if axis == "x" else member.buckling_length_y
        self.give(Stage.MEMBER, f"buckling length about {axis}", f"L_0{axis}", length, "mm")
        self.inertia(axis)
        self.area()
        self.calculate(
            Stage.MEMBER,
            f"radius of gyration about {axis}",
            f"i_{axis}",
            f"sqrt(I_{axis} / A)",
            "mm",
        )
        self.calculate(
            Stage.MEMBER,
            f"slenderness about {axis}",
            f"lambda_{axis}",
            f"L_0{axis} / i_{axis}",
            clause="6.5.3",
        )

    # Loads and forces

    def _combined(self, name: str, symbol: str, unit: str, symbols: Mapping[str, str]) -> None:
        """Sum of the actions of the combination. ``symbols`` holds one symbol by action."""
        terms = [
            symbols[action] if factor == 1 else f"{_digits(factor)} * {symbols[action]}"
            for action, factor in self.context.combination.factors
            if action in symbols
        ]
        self.calculate(Stage.LOADS, name, symbol, " + ".join(terms) or "0", unit)

    def load(self, name: str, symbol: str, *, only_variable: bool = False) -> None:
        """Uniform load of the combination, for ``check_beam``."""
        beam = self.context.beam
        present = {action for action, _ in self.context.combination.factors}
        symbols = {}
        for number, (action, value) in enumerate(beam.loads.items(), 1):
            if action not in present or (only_variable and action not in beam.variable):
                continue
            symbols[action] = f"q_{number}"
            if action != beam.self_weight:
                self.give(
                    Stage.LOADS, "characteristic load", f"q_{number}", value, "N/mm", subject=action
                )
                continue
            self.area()
            density = self.context.member.material.density
            self.give(Stage.LOADS, "mean density", "rho", density * 1e-9, "kg/mm3")
            self.give(Stage.LOADS, "gravity", "g", GRAVITY, "N/kg")
            self.calculate(
                Stage.LOADS,
                "characteristic load",
                f"q_{number}",
                "rho * g * A",
                "N/mm",
                subject=action,
            )
        self._combined(name, symbol, "N/mm", symbols)

    def force(self, component: str) -> str:
        """Writes a design force and returns its symbol."""
        name, unit = _FORCE_NAMES[component]
        symbol = f"{_SYMBOLS[component]}d"
        context = self.context
        if context.beam is not None:
            self.load("design load", "q_d")
            self.span()
            formula = (_BEAM_MOMENT if component == "Mx" else _BEAM_SHEAR)[context.beam.supports]
            self.calculate(Stage.LOADS, f"design {name}", symbol, formula, unit)
        elif context.effects is not None:
            symbols = {}
            present = {action for action, _ in context.combination.factors}
            for number, (action, forces) in enumerate(context.effects.items(), 1):
                if action not in present or not forces[component]:
                    continue
                symbols[action] = f"{_SYMBOLS[component]}{number}"
                self.give(
                    Stage.LOADS,
                    f"characteristic {name}",
                    symbols[action],
                    forces[component],
                    unit,
                    subject=action,
                )
            self._combined(f"design {name}", symbol, unit, symbols)
        else:
            self.give(Stage.LOADS, f"design {name}", symbol, context.forces[component], unit)
        return symbol

    # Strength

    def kmod(self) -> None:
        kmod1, kmod2 = kmod_factors(self.context.duration, self.context.moisture)
        self.give(Stage.STRENGTH, "load duration factor", "kmod1", kmod1, clause="Table 4")
        self.give(Stage.STRENGTH, "moisture factor", "kmod2", kmod2, clause="Table 5")
        self.calculate(
            Stage.STRENGTH, "modification factor", "kmod", "kmod1 * kmod2", clause="5.8.4"
        )

    def strength(self, kind: str) -> None:
        """Design strength: "fm", "ft0", "fc0" or "fv"."""
        name = {
            "fm": "bending strength",
            "ft0": "tensile strength",
            "fc0": "compressive strength",
            "fv": "shear strength",
        }[kind]
        timber = self.timber
        characteristic = getattr(timber, f"{kind}_k")
        if characteristic is None:
            self.strength("fc0")
            factor = "0.12" if timber.wood_type is WoodType.SOFTWOOD else "0.10"
            formula, clause = f"{factor} * fc0_d", "6.4.2, INT-02"
        else:
            self.kmod()
            gamma, value = ("gamma_v", GAMMA_SHEAR) if kind == "fv" else ("gamma_n", GAMMA_NORMAL)
            self.give(Stage.STRENGTH, f"characteristic {name}", f"{kind}_k", characteristic, "MPa")
            self.give(Stage.STRENGTH, "partial factor", gamma, value, clause="5.8.5")
            formula = f"kmod * {kind}_k / {gamma}"
            clause = "5.8.3, INT-02" if kind == "fv" else "5.8.3"
        self.calculate(Stage.STRENGTH, f"design {name}", f"{kind}_d", formula, "MPa", clause=clause)

    @property
    def timber(self) -> Timber:
        return self.context.member.material

    # Stresses

    def axial_stress(self) -> None:
        area = self.net_area()
        force = self.force("N")
        tension = self.context.forces["N"] > 0
        name, symbol = (
            ("tensile stress", "sigma_t") if tension else ("compressive stress", "sigma_c")
        )
        self.calculate(Stage.CHECK, name, symbol, f"abs({force}) / {area}", "MPa")

    def bending_stress(self, axis: str) -> None:
        self.modulus(axis)
        force = self.force(f"M{axis}")
        self.calculate(
            Stage.CHECK,
            f"bending stress about {axis}",
            f"sigma_{axis}",
            f"abs({force}) / W_{axis}",
            "MPa",
        )

    def bending_axes(self) -> list[str]:
        """Axes with bending, with their stresses written."""
        axes = [axis for axis in "xy" if self.context.forces[f"M{axis}"]]
        for axis in axes:
            self.bending_stress(axis)
        if axes:
            self.strength("fm")
        return axes

    def two_equations(self, axial: tuple[str, str], clause: str) -> None:
        """Both equations of combined effects, and the larger result."""
        axes = self.bending_axes()
        if axes:
            k_m = normal_stress.bending_reduction(self.context.member.section)
            self.give(Stage.CHECK, "biaxial bending factor", "k_M", k_m, clause="6.3.5")
        for main, term in zip("xy", axial, strict=True):
            terms = [term] if term else []
            for axis in axes:
                reduction = "" if axis == main else "k_M * "
                terms.append(f"{reduction}sigma_{axis} / fm_d")
            name = "first equation" if main == "x" else "second equation"
            self.calculate(Stage.CHECK, name, f"ratio_{main}", " + ".join(terms), clause=clause)
        self.ratio("max(ratio_x, ratio_y)", clause)


def _minimum_area(sheet: _Sheet) -> None:
    sheet.area()
    minimum = detailing.minimum_dimensions(secondary=sheet.context.secondary)
    sheet.give(Stage.CHECK, "minimum area", "A_min", minimum.area, "mm2", clause="9.2.1")
    sheet.ratio("A_min / A", "9.2.1")


def _minimum_thickness(sheet: _Sheet) -> None:
    sheet.sides()
    side = "min(b, h)" if "b" in sheet.known else "d"
    minimum = detailing.minimum_dimensions(secondary=sheet.context.secondary)
    sheet.calculate(Stage.MEMBER, "thickness", "t", side, "mm")
    sheet.give(Stage.CHECK, "minimum thickness", "t_min", minimum.thickness, "mm", clause="9.2.1")
    sheet.ratio("t_min / t", "9.2.1")


def _maximum_length(sheet: _Sheet) -> None:
    member = sheet.context.member
    sheet.sides()
    for axis, length in (("x", member.buckling_length_x), ("y", member.buckling_length_y)):
        sheet.give(Stage.MEMBER, f"buckling length about {axis}", f"L_0{axis}", length, "mm")
    formula = "max(L_0x / h, L_0y / b)" if "b" in sheet.known else "max(L_0x / d, L_0y / d)"
    sheet.calculate(Stage.CHECK, "length over side", "n", formula, clause="9.3")
    tension = sheet.context.forces["N"] > 0
    limit = detailing.MAX_LENGTH_TENSION if tension else detailing.MAX_LENGTH_COMPRESSION
    sheet.give(Stage.CHECK, "largest length over side", "n_max", limit, clause="9.3")
    sheet.ratio("n / n_max", "9.3")


def _slenderness(sheet: _Sheet) -> None:
    sheet.slenderness("x")
    sheet.slenderness("y")
    sheet.calculate(Stage.CHECK, "slenderness", "lambda", "max(lambda_x, lambda_y)", clause="6.5.3")
    limit = stability.MAX_SLENDERNESS
    sheet.give(Stage.CHECK, "largest slenderness", "lambda_max", limit, clause="6.5.3")
    sheet.ratio("max(lambda_x, lambda_y) / lambda_max", "6.5.3")


def _tension(sheet: _Sheet) -> None:
    sheet.axial_stress()
    sheet.strength("ft0")
    sheet.ratio("sigma_t / ft0_d", "6.3.2")


def _compression(sheet: _Sheet) -> None:
    sheet.axial_stress()
    sheet.strength("fc0")
    sheet.ratio("sigma_c / fc0_d", "6.3.3")


def _bending(sheet: _Sheet) -> None:
    if sheet.context.forces["Mx"] and sheet.context.forces["My"]:
        sheet.two_equations(("", ""), "6.3.5")
        return
    (axis,) = sheet.bending_axes()
    sheet.ratio(f"sigma_{axis} / fm_d", "6.3.4")


def _bending_and_tension(sheet: _Sheet) -> None:
    sheet.axial_stress()
    sheet.strength("ft0")
    sheet.two_equations(("sigma_t / ft0_d",) * 2, "6.3.6")


def _bending_and_compression(sheet: _Sheet) -> None:
    sheet.axial_stress()
    sheet.strength("fc0")
    sheet.two_equations(("(sigma_c / fc0_d)**2",) * 2, "6.3.7")


def _buckling(sheet: _Sheet) -> None:
    timber = sheet.timber
    sheet.axial_stress()
    sheet.strength("fc0")
    sheet.give(
        Stage.STRENGTH, "fifth percentile of the modulus of elasticity", "E_05", timber.E_05, "MPa"
    )
    sheet.give(
        Stage.CHECK, "straightness factor", "beta_c", stability.BETA_C_SOLID, clause="6.5.5, INT-17"
    )
    for axis in "xy":
        sheet.slenderness(axis)
        relative = sheet.calculate(
            Stage.CHECK,
            f"relative slenderness about {axis}",
            f"lambda_rel{axis}",
            f"lambda_{axis} / pi * sqrt(fc0_k / E_05)",
            clause="6.5.4",
        )
        name = f"buckling factor about {axis}"
        if stability.buckling_factor(relative) == 1:
            sheet.give(Stage.CHECK, name, f"k_c{axis}", 1.0, clause="6.5.5")
            continue
        sheet.calculate(
            Stage.CHECK,
            f"auxiliary factor about {axis}",
            f"k_{axis}",
            f"0.5 * (1 + beta_c * (lambda_rel{axis} - 0.3) + lambda_rel{axis}**2)",
            clause="6.5.5",
        )
        sheet.calculate(
            Stage.CHECK,
            name,
            f"k_c{axis}",
            f"1 / (k_{axis} + sqrt(k_{axis}**2 - lambda_rel{axis}**2))",
            clause="6.5.5",
        )
    sheet.two_equations(("sigma_c / (k_cx * fc0_d)", "sigma_c / (k_cy * fc0_d)"), "6.5.5")


def _lateral_stability(sheet: _Sheet) -> None:
    context = sheet.context
    section = context.member.section
    # The axis whose ratio is the largest, as in the check. Each axis has a sheet.
    axes = [
        axis
        for axis, depth, breadth in (
            ("x", section.height, section.width),
            ("y", section.width, section.height),
        )
        if context.forces[f"M{axis}"] and depth >= breadth
    ]
    candidates = [_lateral_sheet(context, axis) for axis in axes]
    worst = max(candidates, key=lambda candidate: candidate.known["ratio"].value)
    sheet.steps, sheet.known = worst.steps, worst.known


def _lateral_sheet(context: Context, axis: str) -> _Sheet:
    sheet = _Sheet(context)
    depth, breadth = ("h", "b") if axis == "x" else ("b", "h")
    sheet.sides()
    sheet.strength("fm")
    sheet.give(Stage.STRENGTH, "modulus of elasticity", "E", sheet.timber.E, "MPa")
    sheet.calculate(
        Stage.STRENGTH, "effective modulus of elasticity", "E_ef", "kmod * E", "MPa", clause="5.8.7"
    )
    sheet.give(
        Stage.MEMBER, "distance between lateral supports", "L_1", context.unbraced_length, "mm"
    )
    sheet.calculate(
        Stage.CHECK,
        "lateral stability factor",
        "beta_M",
        f"4 / pi * 4 / 1.4 * ({depth} / {breadth})**1.5 / sqrt({depth} / {breadth} - 0.63)",
        clause="6.5.6",
    )
    sheet.calculate(Stage.CHECK, "distance over width", "n_1", f"L_1 / {breadth}", clause="6.5.6")
    sheet.calculate(
        Stage.CHECK,
        "largest distance over width",
        "n_1max",
        "E_ef / (beta_M * fm_d)",
        clause="6.5.6",
    )
    # Asks the function of the check which condition decides, so that rounding cannot
    # lead to another one. Without stress, only the first condition gives a ratio.
    values = design_values(sheet.timber, context.duration, context.moisture)
    b, h = sheet.known[breadth].value, sheet.known[depth].value
    if stability.lateral_stability(0, context.unbraced_length, b, h, values) > 0:
        sheet.ratio("n_1 / n_1max", "6.5.6")
        return sheet
    sheet.bending_stress(axis)
    stress = f"sigma_{axis}"
    if context.forces["N"] < 0:
        sheet.axial_stress()
        stress += " + sigma_c"
    sheet.calculate(Stage.CHECK, "largest compressive stress", "sigma_max", stress, "MPa")
    sheet.calculate(
        Stage.CHECK,
        "stress limit for lateral stability",
        "sigma_lim",
        "E_ef / (n_1 * beta_M)",
        "MPa",
        clause="6.5.6",
    )
    sheet.ratio("sigma_max / sigma_lim", "6.5.6")
    return sheet


def _shear(sheet: _Sheet) -> None:
    forces = sheet.context.forces
    sheet.area()
    force = sheet.force("Vx" if abs(forces["Vx"]) > abs(forces["Vy"]) else "Vy")
    factor = sheet.context.member.section.shear_stress_factor
    sheet.give(Stage.CHECK, "shear stress factor", "k_tau", factor, clause="6.4.2")
    sheet.calculate(
        Stage.CHECK, "shear stress", "tau", f"k_tau * abs({force}) / A", "MPa", clause="6.4.2"
    )
    sheet.strength("fv")
    sheet.ratio("tau / fv_d", "6.4.2")


def _torsion(sheet: _Sheet) -> None:
    sheet.sides()
    modulus = sheet.context.member.section.torsion_modulus
    sheet.give(Stage.MEMBER, "torsion modulus", "W_t", modulus, "mm3")
    force = sheet.force("T")
    sheet.calculate(
        Stage.CHECK, "torsion stress", "tau", f"abs({force}) / W_t", "MPa", clause="6.4.5"
    )
    sheet.strength("fv")
    sheet.ratio("tau / fv_d", "6.4.5")


def _bearing(sheet: _Sheet) -> None:
    beam = sheet.context.beam
    sheet.sides()
    sheet.load("design load", "q_d")
    sheet.span()
    _reaction(sheet, "q_d")
    sheet.give(Stage.MEMBER, "bearing length", "c", beam.bearing_length, "mm")
    sheet.calculate(Stage.CHECK, "bearing stress", "sigma_90", "R / (b * c)", "MPa")
    sheet.strength("fc0")
    # The support is at the end of the beam.
    sheet.give(Stage.STRENGTH, "bearing factor", "alpha_n", 1.0, clause="6.2.4")
    formula, clause = "0.25 * fc0_d * alpha_n", "6.3.3"
    if sheet.timber.fc90_k is not None:
        name = "characteristic strength perpendicular to the grain"
        sheet.give(Stage.STRENGTH, name, "fc90_k", sheet.timber.fc90_k, "MPa")
        formula = "min(0.25 * fc0_d * alpha_n, kmod * fc90_k / gamma_n)"
        clause = "6.3.3, INT-01"
    name = "design strength perpendicular to the grain"
    sheet.calculate(Stage.STRENGTH, name, "fc90_d", formula, "MPa", clause=clause)
    sheet.ratio("sigma_90 / fc90_d", "6.3.3")


def _flexibilities(sheet: _Sheet) -> None:
    """Section and stiffness that the deflections need."""
    member = sheet.context.member
    sheet.span()
    sheet.area()
    sheet.inertia("x")
    sheet.give(Stage.MEMBER, "modulus of elasticity", "E", member.material.E, "MPa")
    sheet.give(Stage.MEMBER, "shear modulus", "G", member.material.G, "MPa")
    factor = member.section.shear_deformation_factor
    sheet.give(Stage.MEMBER, "shear deformation factor", "k_s", factor)
    if sheet.context.beam.supports is Supports.FIXED_PINNED:
        name = "bending flexibility"
        sheet.calculate(Stage.MEMBER, name, "a_M", "L**3 / (E * I_x)", "mm/N")
        sheet.calculate(Stage.MEMBER, "shear flexibility", "a_V", "k_s * L / (G * A)", "mm/N")


def _reaction(sheet: _Sheet, load: str) -> None:
    formula = f"{load} * L / 2"
    if sheet.context.beam.supports is Supports.FIXED_PINNED:
        _flexibilities(sheet)
        formula = _PROPPED_REACTION.format(q=load)
    sheet.calculate(Stage.LOADS, "reaction at the simple support", "R", formula, "N")


def _elastic_deflection(sheet: _Sheet, name: str, symbol: str, load: str) -> None:
    supports = sheet.context.beam.supports
    _flexibilities(sheet)
    if supports is Supports.FIXED_PINNED:
        _reaction(sheet, load)
        position = propped_deflection_position(sheet.context.member)
        name_x = "position of the largest deflection, from the fixed end, over the span"
        sheet.give(Stage.CHECK, name_x, "x_r", position)
        formula = _PROPPED_DEFLECTION.format(q=load)
    else:
        bending, shear = (formula.format(q=load) for formula in _BEAM_DEFLECTION[supports])
        sheet.calculate(Stage.CHECK, "deflection from bending", "delta_M", bending, "mm")
        sheet.calculate(Stage.CHECK, "deflection from shear", "delta_V", shear, "mm")
        formula = "delta_M + delta_V"
    sheet.calculate(Stage.CHECK, name, symbol, formula, "mm")


def _digits(value: float) -> str:
    """Number to write in a formula, without loss of precision."""
    return f"{float(value):.15g}"


def _limit_clause(beam: BeamContext, name: str) -> str:
    """Source of a deflection limit. Empty if the user gave one outside Table 21."""
    if beam.supports is Supports.CANTILEVER:
        loose, strict = deflection.LOOSE_CANTILEVER_LIMITS, deflection.CANTILEVER_LIMITS
    else:
        loose, strict = deflection.LOOSE_SPAN_LIMITS, deflection.SPAN_LIMITS
    if not getattr(loose, name) <= getattr(beam.limits, name) <= getattr(strict, name):
        return ""
    clause = "Table 21"
    if getattr(beam.limits, name) == getattr(strict, name):
        clause += ", INT-08"
    if beam.supports in (Supports.FIXED_FIXED, Supports.FIXED_PINNED):
        clause += ", INT-18"
    return clause


def _deflection_ratio(sheet: _Sheet, symbol: str, name: str) -> None:
    """``name`` is the field of ``DeflectionLimits``."""
    span_over = getattr(sheet.context.beam.limits, name)
    clause = _limit_clause(sheet.context.beam, name)
    limit = f"L / {_digits(span_over)}"
    sheet.calculate(Stage.CHECK, "deflection limit", "delta_lim", limit, "mm", clause=clause)
    sheet.ratio(f"abs({symbol}) / delta_lim", "8.2")


def _instantaneous(sheet: _Sheet) -> None:
    sheet.load("load of the rare combination", "q_s")
    _elastic_deflection(sheet, "instantaneous deflection", "delta_inst", "q_s")
    _deflection_ratio(sheet, "delta_inst", "instantaneous")


def _from_variable_actions(sheet: _Sheet) -> None:
    sheet.load("load of the variable actions", "q_s", only_variable=True)
    _elastic_deflection(sheet, "deflection from variable actions", "delta_var", "q_s")
    cantilever = sheet.context.beam.supports is Supports.CANTILEVER
    sheet.give(Stage.CHECK, "absolute limit", "delta_abs", 15, "mm", clause="8.2")
    sheet.calculate(
        Stage.CHECK,
        "deflection limit",
        "delta_lim",
        f"min(L / {250 if cantilever else 500}, delta_abs)",
        "mm",
        clause="8.2",
    )
    sheet.ratio("abs(delta_var) / delta_lim", "8.2")


def _final(sheet: _Sheet) -> None:
    _final_deflection(sheet)
    _deflection_ratio(sheet, "delta_fin", "final")


def _net_final(sheet: _Sheet) -> None:
    _final_deflection(sheet)
    sheet.give(Stage.CHECK, "camber", "delta_0", sheet.context.beam.camber, "mm")
    sheet.calculate(
        Stage.CHECK, "net final deflection", "delta_net", "delta_fin - delta_0", "mm", clause="8.2"
    )
    _deflection_ratio(sheet, "delta_net", "net_final")


def _final_deflection(sheet: _Sheet) -> None:
    sheet.load("load of the quasi-permanent combination", "q_s")
    _elastic_deflection(sheet, "elastic deflection", "delta_el", "q_s")
    creep = deflection.creep_factor(sheet.context.moisture)
    sheet.give(Stage.CHECK, "creep factor", "phi", creep, clause="Table 20")
    sheet.calculate(
        Stage.CHECK, "final deflection", "delta_fin", "delta_el * (1 + phi)", "mm", clause="8.1"
    )


_WRITERS: dict[str, Callable[[_Sheet], None]] = {
    "minimum area": _minimum_area,
    "minimum thickness": _minimum_thickness,
    "maximum length": _maximum_length,
    "slenderness": _slenderness,
    "tension": _tension,
    "compression": _compression,
    "bending": _bending,
    "bending and tension": _bending_and_tension,
    "bending and compression": _bending_and_compression,
    "buckling": _buckling,
    "lateral stability": _lateral_stability,
    "shear": _shear,
    "torsion": _torsion,
    "bearing": _bearing,
    "instantaneous deflection": _instantaneous,
    "deflection from variable actions": _from_variable_actions,
    "final deflection": _final,
    "net final deflection": _net_final,
}
"""One writer for each check name of ``strasio.quick_check.timber``."""
