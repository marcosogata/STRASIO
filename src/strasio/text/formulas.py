"""Formulas of ``strasio.core.report.Step`` as simple HTML."""

import ast
from collections.abc import Callable

from strasio.core.report import Stage, Step
from strasio.text.units import MINUS, System, convert, number

_GREEK = {
    "alpha": "α",
    "beta": "β",
    "delta": "δ",
    "gamma": "γ",
    "lambda": "λ",
    "phi": "φ",
    "rho": "ρ",
    "sigma": "σ",
    "tau": "τ",
}

# Symbols that do not follow the rule "letter, underscore, index".
_SPECIAL = {
    "E_05": ("E", "0,05"),
    "E_ef": ("E", "0,ef"),
    "L_0x": ("L", "0,x"),
    "L_0y": ("L", "0,y"),
    "A_min": ("A", "mín"),
    "A_net": ("A", "líq"),
    "beta_M": ("β", "M"),
    "delta_abs": ("δ", "abs"),
    "delta_lim": ("δ", "lim"),
    "delta_net": ("δ", "líq"),
    "gamma_n": ("γ", "w"),
    "gamma_v": ("γ", "w,v"),
    "k_cx": ("k", "c,x"),
    "k_cy": ("k", "c,y"),
    "k_tau": ("k", "τ"),
    "kmod": ("k", "mod"),
    "kmod1": ("k", "mod1"),
    "kmod2": ("k", "mod2"),
    "lambda_max": ("λ", "máx"),
    "lambda_relx": ("λ", "rel,x"),
    "lambda_rely": ("λ", "rel,y"),
    "n_1max": ("n", "1,lim"),
    "n_max": ("n", "lim"),
    "ratio": ("η", ""),
    "ratio_x": ("η", "x"),
    "ratio_y": ("η", "y"),
    "sigma_max": ("σ", "máx"),
    "t_min": ("t", "mín"),
}


def symbol(name: str) -> str:
    """Symbol with its index, such as f<sub>m,d</sub> for "fm_d"."""
    letter, index = _SPECIAL.get(name) or _split(name)
    return f"{letter}<sub>{index}</sub>" if index else letter


def _split(name: str) -> tuple[str, str]:
    head, _, index = name.partition("_")
    if head[0] == "f" and len(head) > 1:  # strengths, such as fc90_k
        return "f", f"{head[1:]},{index}"
    if head in "MV" and len(index) > 1:  # forces, such as M_xd or V_y2
        index = f"{index[0]},{index[1:]}"
    return _GREEK.get(head, head), index


def formula(step: Step) -> str:
    """Formula with symbols, such as q<sub>d</sub> · L² / 8. Empty for given values."""
    return _write(step.formula, symbol) if step.formula else ""


def numbers(step: Step) -> str:
    """Formula with the numbers in place of the symbols, in the units of ``system_of``."""
    if not step.formula:
        return ""
    system = system_of(step)
    values = {item.symbol: convert(item.value, item.unit, system) for item in step.inputs}
    return _write(step.formula, lambda name: number(values[name]))


def system_of(step: Step) -> System:
    """Loads and forces read better in kN and m, stresses in N and mm."""
    return System.KN_M if step.stage is Stage.LOADS else System.N_MM


# Strength of each operator. A part with a weaker one needs brackets.
_SUM, _PRODUCT, _POWER, _ATOM = range(1, 5)


def _write(expression: str, name: Callable[[str], str]) -> str:
    return _node(ast.parse(expression, mode="eval").body, name)[0]


def _node(node: ast.expr, name: Callable[[str], str]) -> tuple[str, int]:
    """Text of a part of the formula and the strength of its weakest operator."""
    match node:
        case ast.Constant(value=value):
            return number(value), _ATOM
        case ast.Name(id="pi"):
            return "π", _ATOM
        case ast.Name(id=identifier):
            text = name(identifier)
            if text.startswith(MINUS):
                return text, _SUM
            return text, _PRODUCT if "·" in text else _ATOM  # a power of ten is a product
        case ast.Call(func=ast.Name(id=function), args=arguments):
            texts = "; ".join(_node(argument, name)[0] for argument in arguments)
            if function == "abs":
                return f"|{texts}|", _ATOM
            label = {"sqrt": "√", "max": "máx", "min": "mín"}[function]
            return f"{label}({texts})", _ATOM
        case ast.BinOp(left=left, op=ast.Pow(), right=ast.Constant(value=power)):
            return f"{_part(left, name, _ATOM)}<sup>{number(power)}</sup>", _POWER
        case ast.BinOp(left=left, op=ast.Mult(), right=right):
            return f"{_part(left, name, _PRODUCT)} · {_part(right, name, _PRODUCT)}", _PRODUCT
        case ast.BinOp(left=left, op=ast.Div(), right=right):
            return f"{_part(left, name, _PRODUCT)} / {_part(right, name, _POWER)}", _PRODUCT
        case ast.BinOp(left=left, op=ast.Add(), right=right):
            added = _part(right, name, _SUM)
            if added.startswith(MINUS):
                added = f"({added})"
            return f"{_part(left, name, _SUM)} + {added}", _SUM
        case ast.BinOp(left=left, op=ast.Sub(), right=right):
            return f"{_part(left, name, _SUM)} \u2212 {_part(right, name, _PRODUCT)}", _SUM
    raise ValueError(f"cannot write {ast.dump(node)}")


def _part(node: ast.expr, name: Callable[[str], str], needed: int) -> str:
    text, strength = _node(node, name)
    return text if strength >= needed else f"({text})"
