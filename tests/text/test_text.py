"""Portuguese texts, numbers and formulas."""

import re
from math import pi, sqrt

import pytest
from random_cases import DEAD, WIND, actions_report, beam_report, forces_report

from strasio import text
from strasio.codes.nbr7190.moisture import MoistureClass
from strasio.codes.nbr7190.stability import EndConditions
from strasio.codes.nbr8681 import PermanentType, VariableType
from strasio.core import LoadDuration, Supports
from strasio.core.report import Quantity, Stage, Step
from strasio.text import portuguese
from strasio.text.formulas import system_of
from strasio.text.units import System, convert

NB = "\u00a0"


@pytest.fixture(scope="module")
def reports():
    result = [forces_report(seed) for seed in range(150)]
    result += [actions_report(seed) for seed in range(150)]
    result += [beam_report(supports, seed) for supports in Supports for seed in range(60)]
    return result


def _steps(reports):
    return [step for report in reports for check in report.checks for step in check.steps]


def test_every_name_has_a_translation(reports):
    assert {check.name for report in reports for check in report.checks} == set(portuguese._CHECKS)
    bases = {re.sub(r" about [xy]$", "", step.name) for step in _steps(reports)}
    bases |= {"bearing length", "camber"}
    assert bases == set(portuguese._STEPS)
    omissions = {item for report in reports for item in report.not_checked}
    assert omissions == set(portuguese._OMISSIONS)


# Words of the original and what the translation must have.
WORDS = {
    r"\bbending": "flex|flet",
    r"\bbending and tension": "flexotração",
    r"\bbending and compression": "flexocompressão",
    r"\btensi(on|le)": "tração",
    r"\bcompressi(on|ve)": "compressão",
    r"\bshear (stress|strength)": "cisalhamento",
    r"\bshear force": "cortante",
    r"\btor(sion|que)": "torção",
    r"\bdeflection": "flecha|parcela",
    r"\binstantaneous": "instantânea",
    r"\bfinal": "final",
    r"\bnet\b": "líquida",
    r"\bcharacteristic": "característic",
    r"\bdesign (load|axial|moment|shear|torque|strength|bending|tensile|compr)": "de cálculo",
    r"\bminimum": "mínim",
    r"\b(maximum|largest|limit)": "máxim|maior|limite|lim",
    r"\barea\b": "área|inércia",
    r"\bthickness": "espessura|dimensão",
    r"\bmodulus of elasticity": "módulo de elasticidade",
    r"\bfirst": "primeir",
    r"\bsecond equation": "segund",
    r"\bwidth": "largura",
    r"\bheight": "altura",
    r"\bload\b": "carga",
    r"\breaction": "reação",
    r"\brare": "rara",
    r"\bquasi-permanent": "quase permanente",
    r"\bvariable": "variáveis",
    r"\blateral stability": "estabilidade lateral",
    r"\bconnection": "ligaç|ligad",
    r"\bfixed end": "engaste",
    r"\bsimple support": "apoio simples",
    r"\bfire": "incêndio",
    r"\bnotch": "entalhe",
    r"\bholes": "furos",
    r"\bvibration": "vibração",
}


def test_translations_keep_the_meaning():
    """Catches translations that change places."""
    tables = portuguese._CHECKS | portuguese._STEPS | portuguese._OMISSIONS
    for english, translated in tables.items():
        for word, expected in WORDS.items():
            if re.search(word, english):
                assert re.search(expected, translated.lower()), (english, translated)


@pytest.mark.parametrize(
    "options",
    [Supports, LoadDuration, PermanentType, VariableType, EndConditions, MoistureClass],
)
def test_every_option_has_a_name(options):
    names = [text.option(value) for value in options]
    assert len(set(names)) == len(names)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (0, "0"),
        (150, "150"),
        (1.35, "1,35"),
        (6.9555, "6,955"),
        (33.3333, "33,33"),
        (17388.7, f"17{NB}389"),
        (60_000, f"60{NB}000"),
        (999_999.9, "10<sup>6</sup>"),
        (4e6, "4·10<sup>6</sup>"),
        (21.74e6, "2,174·10<sup>7</sup>"),
        (0.00981, "0,00981"),
        (0.000142857, "1,429·10<sup>\u22124</sup>"),
        (-82.5, "\u221282,5"),
    ],
)
def test_numbers(value, expected):
    if expected.startswith("10<"):
        expected = "1·" + expected
    assert text.number(value) == expected


def test_numbers_with_fixed_decimals():
    assert text.number(9.4, 1) == "9,4"
    assert text.number(12345.678, 2) == f"12{NB}345,68"
    assert text.number(-0.001, 1) == "0,0"
    with pytest.raises(ValueError):
        text.number(float("nan"))


def test_quantities_in_both_systems():
    assert text.quantity(5000, "mm") == f"5{NB}000{NB}mm"
    assert text.quantity(5000, "mm", System.KN_M) == f"5{NB}m"
    assert text.quantity(21.74e6, "N mm", System.KN_M) == f"21,74{NB}kN·m"
    assert text.quantity(0.5, "") == "0,5"


def test_symbols():
    assert text.symbol("fm_d") == "f<sub>m,d</sub>"
    assert text.symbol("fc90_k") == "f<sub>c90,k</sub>"
    assert text.symbol("M_xd") == "M<sub>x,d</sub>"
    assert text.symbol("V_y12") == "V<sub>y,12</sub>"
    assert text.symbol("q_1") == "q<sub>1</sub>"
    assert text.symbol("lambda") == "λ"
    assert text.symbol("sigma_90") == "σ<sub>90</sub>"
    assert text.symbol("h") == "h"


def test_no_two_symbols_look_the_same(reports):
    for report in reports:
        for check in report.checks:
            symbols = {step.result.symbol for step in check.steps}
            assert len({text.symbol(item) for item in symbols}) == len(symbols)


def _step(formula, *inputs, stage=Stage.CHECK):
    return Step(name="area", result=Quantity("A", 1), stage=stage, formula=formula, inputs=inputs)


def test_formulas():
    q, span = Quantity("q_d", -6.955, "N/mm"), Quantity("L", 5000, "mm")
    step = _step("q_d * L**2 / 8", q, span, stage=Stage.LOADS)
    assert text.formula(step) == "q<sub>d</sub> · L<sup>2</sup> / 8"
    assert text.numbers(step) == "(\u22126,955) · 5<sup>2</sup> / 8"
    assert text.numbers(_step("L + q_d", q, span)) == f"5{NB}000 + (\u22126,955)"
    assert text.formula(_step("L / (q_d + 1)", q, span)) == "L / (q<sub>d</sub> + 1)"
    assert text.formula(_step("L / (q_d * L)", q, span)) == "L / (q<sub>d</sub> · L)"
    assert text.formula(_step("L - (q_d - L)", q, span)) == "L \u2212 (q<sub>d</sub> \u2212 L)"
    assert text.formula(_step("max(L, sqrt(L))", span)) == "máx(L; √(L))"
    large = Quantity("L", 4e6)
    assert text.numbers(_step("1 / L", large)) == "1 / (4·10<sup>6</sup>)"
    assert text.numbers(_step("L**2", large)) == "(4·10<sup>6</sup>)<sup>2</sup>"
    assert text.formula(_step("")) == text.numbers(_step("")) == ""


def _read(html):
    """Value of a formula, read back from what the program shows."""
    code = html.replace(NB, "").replace("√", "sqrt").replace("π", "pi")
    code = re.sub(r"\|([^|]*)\|", r"abs(\1)", code)
    code = code.replace(",", ".").replace(";", ",").replace("\u2212", "-").replace("·", "*")
    code = code.replace("máx", "max").replace("mín", "min")
    code = code.replace("<sup>", "**(").replace("</sup>", ")")
    return eval(code, {"sqrt": sqrt, "pi": pi})


def test_what_is_shown_gives_the_result(reports):
    """Reads the substituted numbers back and calculates them."""
    for step in _steps(reports):
        if not step.formula:
            continue
        system = system_of(step)
        shown = convert(step.result.value, step.result.unit, system)
        # Four digits leave more error where the formula subtracts, and in sums
        # of loads with opposite signs the error follows the largest term.
        tolerance = 5e-2 if " - " in step.formula else 5e-3
        size = abs(shown)
        if step.result.unit in ("N", "N mm", "N/mm"):
            size = max([size] + [abs(convert(i.value, i.unit, system)) for i in step.inputs])
        assert abs(_read(text.numbers(step)) - shown) <= tolerance * size + 1e-9, step


def test_action_names():
    check = beam_report(Supports.PINNED_PINNED, 1)["bending"]
    assert "Peso próprio" in text.combination(check) or "dead" in text.combination(check)
    subjects = {text.step_name(step) for step in check.steps if step.subject}
    assert all(name.startswith("Carga característica: ") for name in subjects)


def test_combination_and_clause():
    report = actions_report(3)
    check = next(check for check in report.checks if check.factors)
    shown = text.combination(check)
    assert {DEAD.name, WIND.name} & {name for name, _ in check.factors}
    assert all(name in shown for name, _ in check.factors)
    assert "." not in shown
    assert text.clause("Table 21") == "Tabela 21"


def test_unknown_texts_are_shown_in_english():
    assert text.omission("something new") == "something new"
    assert text.check_name("something new") == "something new"
    unknown = Step(name="new about x", result=Quantity("A", 1), stage=Stage.CHECK)
    assert text.step_name(unknown) == "new about x"
