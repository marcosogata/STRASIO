"""Main window and beam dialog. They run without a screen."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import Qt
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton

from strasio import text
from strasio.app import theme
from strasio.app.beam_dialog import BeamDialog, ForceUnit
from strasio.app.beam_input import TIMBERS, BeamInput, InputError, LoadInput
from strasio.app.drawing import moment_shape
from strasio.app.load_dialog import LoadDialog
from strasio.app.main_window import MainWindow
from strasio.app.widgets import NumberField, parse_number
from strasio.codes.nbr7190 import structural_class
from strasio.codes.nbr8681 import PermanentAction, PermanentType, VariableType
from strasio.core import LoadDuration, Member, RectangularSection, Supports
from strasio.core import beam as beam_theory
from strasio.quick_check import check_beam


@pytest.fixture(scope="module")
def app():
    app = QApplication.instance() or QApplication([])
    theme.apply(app)
    return app


def _roof():
    return LoadInput("Cobertura e forro", 4.905, PermanentType.GENERAL_CONSTRUCTION)


def _example(**changes):
    """The approved example."""
    return BeamInput(moisture=2, loads=[_roof()], grouped_permanent=True, **changes)


@pytest.fixture
def dialog(app):
    dialog = BeamDialog(None, _example())
    dialog.show()
    yield dialog
    dialog.close()


def _choose(dialog, supports):
    for button in dialog.supports.buttons():
        if button.supports is supports:
            button.click()


def _rows(table):
    return [
        [table.item(row, column).text() for column in range(table.columnCount())]
        for row in range(table.rowCount())
    ]


# Data


def test_input_gives_the_report_of_check_beam():
    member = Member(
        section=RectangularSection(150, 400), material=structural_class("C24"), length=5000
    )
    dead = PermanentAction("Cobertura e forro", PermanentType.GENERAL_CONSTRUCTION)
    assert _example().report() == check_beam(member, {dead: 4.905}, 2, grouped_permanent=True)


def test_units_of_the_optional_fields():
    data = _example(supports=Supports.FIXED_PINNED, bearing=10, bracing=2.5, camber=1.5)
    member = data.member()
    dead = data.loads[0].action()
    expected = check_beam(
        member,
        {dead: 4.905},
        2,
        supports=Supports.FIXED_PINNED,
        grouped_permanent=True,
        bearing_length=100,
        unbraced_length=2500,
        unbraced_length_uplift=2500,
        camber=1.5,
    )
    assert data.report() == expected


def test_loose_limits_and_free_end():
    strict = _example(supports=Supports.CANTILEVER, span=2).report()
    loose = _example(supports=Supports.CANTILEVER, span=2, loose_limits=True).report()
    name = "final deflection"
    assert strict[name].capacity == pytest.approx(2000 / 150)
    assert loose[name].capacity == pytest.approx(2000 / 75)
    braced = _example(supports=Supports.CANTILEVER, span=2, free_end_braced=True).report()
    assert "lateral stability" in {check.name for check in braced.checks}
    # Has no effect in other support cases.
    assert _example(free_end_braced=True).report() == _example().report()


def test_every_timber_of_the_list_can_be_checked():
    for name in TIMBERS:
        assert _example(timber=name).report().checks


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"camber": 50}, "contraflecha pode ser de até 3,5 mm"),
        ({"bearing": 300}, "metade do vão"),
        ({"bracing": 6}, "maior que o vão"),
        ({"loads": [_roof(), _roof()]}, "mais de uma carga"),
        ({"loads": [LoadInput("Peso próprio", 1, VariableType.WIND)]}, "já entra na conta"),
    ],
)
def test_problems_are_explained_in_portuguese(changes, message):
    data = _example()
    for name, value in changes.items():
        setattr(data, name, value)
    with pytest.raises(InputError, match=message):
        data.report()


@pytest.mark.parametrize(
    ("typed", "value"), [("5", 5), ("2,5", 2.5), ("2.5", 2.5), ("1.234,5", 1234.5), (" -3 ", -3)]
)
def test_numbers_typed_by_the_user(typed, value):
    assert parse_number(typed) == value


@pytest.mark.parametrize("typed", ["", "abc", "nan", "inf", "1,2,3"])
def test_texts_that_are_not_numbers(app, typed):
    with pytest.raises(ValueError):
        parse_number(typed)
    field = NumberField(1, lambda value: value > 0)
    field.setText(typed)
    assert not field.valid
    assert field.property("invalid")


@pytest.mark.parametrize("supports", list(Supports))
def test_moment_diagram_agrees_with_the_beam_theory(supports):
    moments = moment_shape(supports)
    largest = beam_theory.max_moment(1, 1, supports)
    assert max(abs(moment) for moment in moments) == pytest.approx(largest)
    if supports is not Supports.CANTILEVER:
        assert moments[-1] == pytest.approx(-1 / 12 if supports is Supports.FIXED_FIXED else 0)
    if supports.has_fixed_end:
        assert moments[0] < 0


# Beam dialog


def test_dialog_shows_the_approved_example(dialog):
    assert dialog.verdict.text() == "Passa"
    assert dialog.governing.text() == "Governa a flecha final líquida, com 66% do limite."
    assert _rows(dialog.results)[0][:4] == [
        "Flecha final líquida",
        "8.2",
        "Cobertura e forro + PP",
        "9,4 / 14,3 mm",
    ]
    percentages = [
        dialog.results.item(row, 4).data(Qt.ItemDataRole.AccessibleTextRole)
        for row in range(dialog.results.rowCount())
    ]
    assert percentages == ["66%", "59%", "58%", "56%", "52%", "36%", "33%", "8%"]
    assert "9,404 / 14,29" in dialog.calculation.toPlainText().replace("|", "")


def test_chosen_check_shows_its_calculation(dialog):
    dialog.results.selectRow(1)
    assert dialog.calculation_box.title() == "Conta: flexão"
    assert "5,434" in dialog.calculation.toPlainText()


@pytest.mark.parametrize("supports", list(Supports))
def test_each_support_case_gives_its_own_result(dialog, supports):
    _choose(dialog, supports)
    assert dialog.report == _example(supports=supports).report()
    assert dialog.free_end.isVisible() == (supports is Supports.CANTILEVER)
    assert dialog.bearing.isEnabled() == supports.has_simple_support
    dialog.grab()


def test_everything_not_checked_is_on_the_screen(dialog):
    for supports in Supports:
        _choose(dialog, supports)
        QApplication.processEvents()
        shown = dialog.omissions.toPlainText().splitlines()
        assert shown == [text.omission(item) for item in dialog.report.not_checked]
        assert dialog.omissions.verticalScrollBar().maximum() == 0, supports


def test_cantilever_warns_beside_the_result(dialog):
    _choose(dialog, Supports.CANTILEVER)
    assert dialog.warning.isVisible()
    assert "estabilidade lateral" in dialog.warning.text()
    dialog.free_end.click()
    assert not dialog.warning.isVisible()


def test_failure_is_shown(dialog):
    _choose(dialog, Supports.CANTILEVER)
    assert dialog.verdict.text() == "Não passa"
    assert theme.FAIL in dialog.verdict.styleSheet()


def test_wrong_field_clears_the_old_result(dialog):
    dialog.width_.setText("")
    assert dialog.report is None
    assert dialog.verdict.text() == "Sem resultado"
    assert dialog.results.rowCount() == 0
    assert dialog.calculation.toPlainText() == dialog.omissions.toPlainText() == ""
    assert not dialog.warning.isVisible()
    dialog.width_.setText("15")
    assert dialog.verdict.text() == "Passa"


def test_problem_in_the_data_clears_the_old_result(dialog):
    dialog.camber.setText("50")
    assert dialog.report is None
    assert "3,5 mm" in dialog.governing.text()


def test_circular_section(dialog):
    dialog.shape.setCurrentIndex(1)
    assert not dialog.height_.isEnabled()
    assert dialog.report == _example(circular=True).report()
    dialog.grab()


def test_fields_reach_the_report(dialog):
    dialog.width_.setText("12")
    dialog.height_.setText("30")
    dialog.span.setText("4,2")
    dialog.timber.setCurrentText("D40")
    dialog.moisture.setCurrentIndex(2)
    dialog.bearing.setText("8")
    dialog.bracing.setText("2")
    dialog.camber.setText("1")
    dialog.limits.setCurrentIndex(1)
    dialog.grouped.setChecked(False)
    expected = BeamInput(
        width=12,
        height=30,
        span=4.2,
        timber="D40",
        moisture=3,
        loads=[_roof()],
        bearing=8,
        bracing=2,
        camber=1,
        loose_limits=True,
    )
    assert dialog.data == expected
    assert dialog.report == expected.report()


def test_units_change_the_screen_and_not_the_result(dialog):
    before = dialog.report
    dialog.units.setCurrentIndex(1)
    assert dialog.report == before
    assert _rows(dialog.loads)[1] == ["Cobertura e forro", "Permanente", "500,0"]
    assert dialog.loads.horizontalHeaderItem(2).text() == "kgf/m"


def test_no_text_is_cut(dialog):
    for supports in Supports:
        _choose(dialog, supports)
        QApplication.processEvents()
        for part in dialog.findChildren(QLabel) + dialog.findChildren(QPushButton):
            if part.isVisible() and not (isinstance(part, QLabel) and part.wordWrap()):
                assert part.width() >= part.minimumSizeHint().width(), part.text()
        for button in dialog.supports.buttons():
            metrics = QFontMetrics(theme.font(button.FONT_PIXELS, bold=True))
            assert metrics.horizontalAdvance(button.text()) <= button.width() - 4


def test_results_never_scroll(dialog):
    _choose(dialog, Supports.FIXED_PINNED)
    dialog.bearing.setText("10")
    QApplication.processEvents()
    assert dialog.results.rowCount() == 9
    assert dialog.results.verticalScrollBar().maximum() == 0


# Loads


def test_load_dialog_keeps_the_load(app):
    wind = LoadInput("Vento", -1.5, VariableType.WIND, LoadDuration.INSTANTANEOUS)
    load = LoadDialog(None, wind, "kN/m", 1).load()
    assert load == wind
    assert type(load.duration) is LoadDuration
    in_kgf = LoadDialog(None, wind, ForceUnit.KGF.load, ForceUnit.KGF.per_kn)
    assert in_kgf.value.value() == pytest.approx(-152.9, abs=0.01)
    assert in_kgf.load().value == pytest.approx(-1.5)


def test_load_dialog_suggests_the_duration(app):
    dialog = LoadDialog(None, None, "kN/m", 1)
    assert not dialog.accept_button.isEnabled()
    dialog.name.setText("Vento")
    dialog.value.setText("-1,2")
    assert dialog.accept_button.isEnabled()
    assert not dialog.duration.isEnabled()
    dialog.kind.setCurrentIndex(1)
    assert dialog.duration.currentData() == LoadDuration.LONG
    dialog.type.setCurrentIndex(dialog.type.findData(VariableType.WIND))
    assert dialog.duration.currentData() == LoadDuration.INSTANTANEOUS
    assert dialog.load() == LoadInput("Vento", -1.2, VariableType.WIND, LoadDuration.INSTANTANEOUS)


def test_add_edit_and_remove_a_load(dialog, monkeypatch):
    wind = LoadInput("Vento", 1.5, VariableType.WIND, LoadDuration.INSTANTANEOUS)
    monkeypatch.setattr(LoadDialog, "exec", lambda self: QDialog.DialogCode.Accepted)
    monkeypatch.setattr(LoadDialog, "load", lambda self: wind)
    dialog.add_button.click()
    assert dialog.data.loads == [_roof(), wind]
    assert _rows(dialog.loads)[2] == ["Vento", "Variável", "1,50"]
    assert any("Vento" in row[2] for row in _rows(dialog.results))
    dialog.loads.selectRow(1)
    dialog.remove_button.click()
    assert dialog.data.loads == [wind]
    dialog.loads.selectRow(0)
    assert not dialog.remove_button.isEnabled(), "the self-weight cannot be removed"


# Main window


def test_main_window_fits_a_small_screen(app):
    window = MainWindow()
    window.show()
    assert window.minimumSizeHint().width() <= 1366
    assert window.minimumSizeHint().height() <= 720
    assert window.height() <= 720
    window.grab()
    window.close()


def test_beam_dialog_opens_from_the_menu_and_the_toolbar(app):
    window = MainWindow()
    window.show()
    assert window.check_beam.shortcut().toString() == "Ctrl+1"
    window.check_beam.trigger()
    (dialog,) = window.findChildren(BeamDialog)
    assert dialog.isVisible()
    assert dialog.height() <= 690
    dialog.close()
    window.close()


def test_what_is_not_ready_is_disabled(app):
    window = MainWindow()
    assert not window.check_column.isEnabled()
    assert window.check_beam.isEnabled()
