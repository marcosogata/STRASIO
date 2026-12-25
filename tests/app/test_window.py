"""Main window and beam dialog. They run without a screen."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6")

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFontMetrics, QImage, QPainter
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QPushButton

from strasio import text
from strasio.app import theme
from strasio.app.beam_dialog import BeamDialog, ForceUnit
from strasio.app.beam_input import TIMBERS, BeamInput, InputError, LoadInput
from strasio.app.drawing import Drawing, moment_diagram, moment_shape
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


WIND = LoadInput("Vento", -9, VariableType.WIND, LoadDuration.INSTANTANEOUS)
USE = LoadInput("Uso", 4.905, VariableType.RESIDENTIAL)


def _example(**changes):
    """The approved example."""
    return BeamInput(moisture=2, loads=[_roof()], grouped_permanent=True, **changes)


@pytest.fixture(autouse=True)
def no_hidden_errors(monkeypatch):
    """An exception inside a slot of Qt is only printed. Here it fails the test."""
    errors = []
    monkeypatch.setattr("sys.excepthook", lambda *error: errors.append(error[1]))
    yield
    assert not errors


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


def test_type_and_duration_of_the_loads_reach_the_calculation():
    actions = [load.action() for load in (_roof(), WIND, USE)]
    assert actions[0] == PermanentAction("Cobertura e forro", PermanentType.GENERAL_CONSTRUCTION)
    assert (actions[1].type, actions[1].duration) == (
        VariableType.WIND,
        LoadDuration.INSTANTANEOUS,
    )
    assert (actions[2].type, actions[2].duration) == (VariableType.RESIDENTIAL, LoadDuration.LONG)
    loose = _example(loose_limits=True).report()
    assert loose["instantaneous deflection"].capacity == pytest.approx(5000 / 300)
    assert loose["net final deflection"].capacity == pytest.approx(5000 / 250)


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
    ("typed", "value"),
    [
        ("5", 5),
        ("2,5", 2.5),
        ("2.5", 2.5),
        ("0.125", 0.125),
        (",5", 0.5),
        ("1.234,5", 1234.5),
        ("1 234,5", 1234.5),
        ("1500", 1500),
        (" -3 ", -3),
        ("\u22123", -3),
    ],
)
def test_numbers_typed_by_the_user(typed, value):
    assert parse_number(typed) == value


@pytest.mark.parametrize(
    "typed", ["", "abc", "nan", "inf", "1,2,3", "1.500", "-1.500", "1,500.5", "1e3", "12.34,5"]
)
def test_texts_that_are_not_numbers(app, typed):
    with pytest.raises(ValueError):
        parse_number(typed)
    field = NumberField(1, lambda value: value > 0)
    field.setText(typed)
    assert not field.valid
    assert "vírgula" in field.toolTip()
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


@pytest.mark.parametrize("circular", [False, True])
@pytest.mark.parametrize("supports", list(Supports))
def test_everything_not_checked_is_on_the_screen(app, supports, circular):
    """Also with the loads that bring more warnings: variable and upwards."""
    dialog = BeamDialog(None, _example(supports=supports, circular=circular))
    dialog.show()
    for bearing in ("", "10"):
        dialog.bearing.setText(bearing)
        for loads in ([_roof()], [_roof(), USE], [_roof(), USE, WIND]):
            dialog.data.loads = loads
            dialog.recalculate()
            QApplication.processEvents()
            shown = dialog.omissions.toPlainText().splitlines()
            assert shown == [text.omission(item) for item in dialog.report.not_checked]
            assert dialog.omissions.verticalScrollBar().maximum() == 0, shown
    dialog.close()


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
    for row, check in enumerate(dialog._checks):
        red = dialog.results.item(row, 0).foreground().color().name().upper() == theme.FAIL
        assert red == (check.ratio > 1)
    assert dialog.results.currentRow() == 0
    assert _has_text(dialog.results, (4, 24, 120, 16), _red), "also when selected"


def _has_text(widget, box, matches):
    """Whether some pixel of the box has a colour, given as a condition on red, green, blue."""
    left, top, width, height = box
    image = widget.grab().toImage()
    colours = (
        image.pixelColor(x, y).getRgb()[:3]
        for x in range(left, left + width)
        for y in range(top, top + height)
    )
    return any(matches(*colour) for colour in colours)


def _red(red, green, blue):
    return red > 170 and green < 110 and blue < 110


def _dark(red, green, blue):
    return max(red, green, blue) < 110


def test_chosen_load_can_be_read(dialog):
    for row in range(2):
        dialog.loads.selectRow(row)
        box = (4, dialog.loads.horizontalHeader().height() + 22 * row + 3, 90, 16)
        assert _has_text(dialog.loads, box, _dark)


def test_sketch_draws_the_combination_that_governs_bending(dialog):
    sketch = dialog.sketch
    assert sketch.load == pytest.approx(6.955, abs=1e-3)
    assert "1,35 Cobertura e forro" in sketch.toolTip()
    # Upwards: the arrows and the moment change together.
    dialog.data.loads = [LoadInput("Permanente", 2, PermanentType.GENERAL_CONSTRUCTION)]
    dialog.data.loads.append(LoadInput("Vento", -3, VariableType.WIND))
    dialog.recalculate()
    steps = {step.result.symbol: step.result.value for step in dialog.report["bending"].steps}
    assert sketch.load == steps["q_d"]
    assert steps["M_xd"] == pytest.approx(sketch.load * 1e6 * 25 / 8)


def test_moment_diagram_is_on_the_tension_side(app):
    def rows(moment):
        image = QImage(200, 100, QImage.Format.Format_RGB32)
        image.fill(QColor("white"))
        painter = QPainter(image)
        painter.setFont(theme.font(12))
        labels = []

        def write(value):
            labels.append(value)
            return ""

        moments = [moment * value for value in moment_shape(Supports.PINNED_PINNED)]
        moment_diagram(painter, QRectF(20, 20, 160, 50), moments, write)
        painter.end()
        found = [y for y in range(100) if image.pixelColor(60, y).name().upper() == theme.DIAGRAM]
        return found, labels

    sagging, label = rows(1)
    assert min(sagging) <= 22 and label == [pytest.approx(1 / 8)]
    hogging, label = rows(-1)
    assert max(hogging) >= 68 and label == [pytest.approx(-1 / 8)]


@pytest.mark.parametrize("supports", list(Supports))
def test_each_support_has_its_drawing(app, supports):
    """Ink below the left and the right ends: supports and walls differ."""

    def ink(kind):
        image = QImage(160, 80, QImage.Format.Format_RGB32)
        image.fill(QColor("white"))
        painter = QPainter(image)
        Drawing(painter, 30, 30, 40).supports(kind, 100 / 30)
        painter.end()
        return bytes(image.constBits())

    others = [ink(other) for other in Supports if other is not supports]
    assert ink(supports) not in others


def test_wrong_field_clears_the_old_result(dialog):
    dialog.width_.setText("")
    assert dialog.report is None
    assert dialog.verdict.text() == "Sem resultado"
    assert dialog.results.rowCount() == 0
    assert dialog.sketch.data is None, "the old drawing also goes away"
    assert dialog.calculation.toPlainText() == dialog.omissions.toPlainText() == ""
    assert not dialog.warning.isVisible()
    dialog.width_.setText("15")
    assert dialog.verdict.text() == "Passa"


def test_every_way_of_leaving_a_field_wrong(dialog):
    """Sizes that no beam has are refused before the calculation."""
    for field, values in (
        (dialog.width_, ("1e200", "0", "100000", "0,0001")),
        (dialog.height_, ("0", "9999999999")),
        (dialog.span, ("0", "1000", "0,000001")),
        (dialog.bearing, ("0", "-1")),
        (dialog.bracing, ("0",)),
        (dialog.camber, ("-1", "x")),
    ):
        before = field.text()
        if field is dialog.bearing:
            assert field.isEnabled()
        for value in values:
            field.setText(value)
            assert dialog.verdict.text() == "Sem resultado", value
            assert dialog.sketch.data is None
        field.setText(before)
        assert dialog.verdict.text() == "Passa"


def test_unexpected_problem_does_not_leave_the_old_result(dialog, monkeypatch):
    def fail(*args, **kwargs):
        raise OverflowError("too large")

    monkeypatch.setattr("strasio.app.beam_input.check_beam", fail)
    dialog.span.setText("6")
    assert dialog.report is None
    assert dialog.verdict.text() == "Sem resultado"


def test_names_typed_by_the_user_are_plain_text(dialog):
    dialog.data.loads = [_roof(), _roof()]
    for load in dialog.data.loads:
        load.name = "<b>Q & G</b>"
    dialog.recalculate()
    assert dialog.governing.textFormat() is Qt.TextFormat.PlainText
    assert "<b>Q & G</b>" in dialog.governing.text()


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
    assert dialog.loads.item(0, 2).text() == "25,2"
    assert dialog.sketch.unit is ForceUnit.KGF


def test_load_typed_in_kgf(dialog, monkeypatch):
    dialog.units.setCurrentIndex(1)

    def fill(load_dialog):
        load_dialog.name.setText("Telhas")
        load_dialog.value.setText("100")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(LoadDialog, "exec", fill)
    dialog.add_button.click()
    assert dialog.data.loads[-1].value == pytest.approx(0.981)
    dialog.loads.selectRow(1)
    dialog.edit_button.click()
    assert dialog.data.loads[0].name == "Telhas"
    assert dialog.data.loads[0].type is PermanentType.GENERAL_CONSTRUCTION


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
