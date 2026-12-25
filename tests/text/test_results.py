"""Sentences and columns that summarise a report."""

import re

import pytest
from random_cases import DEAD, WIND, actions_report, beam_report, forces_report

from strasio import text
from strasio.codes.nbr7190 import structural_class
from strasio.core import Member, RectangularSection, Supports
from strasio.core.report import Check, Report
from strasio.quick_check import check_beam


@pytest.fixture(scope="module")
def report():
    """The approved example: 15 x 40 cm, C24, 5 m, 500 kgf/m."""
    beam = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    return check_beam(beam, {DEAD: 4.905}, 2, grouped_permanent=True)


def test_sentences_of_the_approved_example(report):
    assert text.verdict(report) == "Passa"
    assert text.governing(report) == "Governa a flecha final líquida, com 66% do limite."


def test_values_and_limits_of_the_approved_example(report):
    shown = {check.name: text.demand_and_limit(check) for check in report.checks}
    assert shown["net final deflection"] == "9,4 / 14,3 mm"
    assert shown["bending"] == "5,43 / 9,26 MPa"
    assert shown["lateral stability"] == "33,3 / 57,8"
    assert shown["shear"] == "0,43 / 1,20 MPa"
    assert shown["minimum thickness"] == "15 ≥ 5 cm"
    assert shown["minimum area"] == "600 ≥ 50 cm²"


def test_summary_of_the_approved_example(report):
    summary = dict(text.summary_steps(report["bending"]))
    assert summary["Momento de cálculo em torno de x"].endswith("= 21,74\u00a0kN·m")
    assert summary["Tensão de flexão em torno de x"].endswith("= 5,434\u00a0MPa")
    assert summary["Resistência de cálculo à flexão"].endswith("= 9,257\u00a0MPa")
    assert list(summary)[-1] == "Aproveitamento"
    assert summary["Aproveitamento"].endswith("= 59%")


def _report(*ratios, name="shear"):
    checks = [Check(name=name, clause="NBR 7190-1:2022, 6.4.2", ratio=ratio) for ratio in ratios]
    return Report(tuple(checks), ())


def test_a_failure_never_reads_as_one_hundred_percent():
    assert text.percentage(1.0) == "100%"
    assert text.percentage(1.0001) == ">100%"
    assert text.percentage(1.0051) == "101%"
    assert text.percentage(0.654) == "65%"
    assert text.percentage(12) == ">999%"
    assert text.verdict(_report(1.0001)) == "Não passa"
    assert text.governing(_report(0.3, 1.0001)) == "Governa o cisalhamento, com >100% do limite."


def test_every_report_can_be_summarised():
    reports = [forces_report(seed) for seed in range(100)]
    reports += [actions_report(seed) for seed in range(60)]
    reports += [beam_report(supports, seed) for supports in Supports for seed in range(40)]
    for report in reports:
        assert text.governing(report).startswith("Governa ")
        for check in report.checks:
            value = text.demand_and_limit(check)
            assert value == "–" or re.search(" [/≥<] ", value)
            summary = text.summary_steps(check)
            assert summary[-1][1].endswith(text.percentage(check.ratio))


def test_minimum_size_that_fails():
    board = Member(
        section=RectangularSection(300, 49.9), material=structural_class("C24"), length=2000
    )
    report = check_beam(board, {DEAD: 0.1}, 1, unbraced_length=100)
    assert text.demand_and_limit(report["minimum thickness"]) == "4,99 < 5 cm"
    assert text.check_name("minimum thickness") == "Espessura mínima"


def test_negative_values_are_shown_without_sign_in_the_comparison():
    beam = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    report = check_beam(beam, {DEAD: 0.5, WIND: -4}, 1)
    assert "\u2212" not in text.demand_and_limit(report["instantaneous deflection"])
