"""Quick check of a beam."""

from collections.abc import Callable
from dataclasses import replace
from enum import Enum
from html import escape

from PySide6.QtCore import QPointF, QRectF, QSignalBlocker, Qt
from PySide6.QtGui import QColor, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from strasio import text
from strasio.app import theme
from strasio.app.beam_input import TIMBERS, BeamInput, InputError
from strasio.app.drawing import Drawing, end_grain, moment_diagram, moment_shape, section_shape
from strasio.app.load_dialog import LoadDialog
from strasio.app.widgets import (
    RATIO_ROLE,
    ColourDelegate,
    NumberField,
    SupportButton,
    UtilisationDelegate,
    group,
    label,
)
from strasio.core import Supports
from strasio.core.beam import GRAVITY
from strasio.core.report import Check, Report
from strasio.text import number

_SIZE = (1040, 610)
_MOST_CHECKS = 9
"""Rows of the results: the most that a beam can have, so that they never scroll."""


class ForceUnit(Enum):
    """Unit of the loads on the screen: unit of load, of moment, and how many make 1 kN."""

    KN = ("kN, m, cm", "kN/m", "kN·m", 1.0)
    KGF = ("kgf, m, cm", "kgf/m", "kgf·m", 1000 / GRAVITY)

    @property
    def label(self) -> str:
        return self.value[0]

    @property
    def load(self) -> str:
        return self.value[1]

    @property
    def moment(self) -> str:
        return self.value[2]

    @property
    def per_kn(self) -> float:
        return self.value[3]

    def write(self, value: float) -> str:
        """Load or moment, given in kN and m."""
        scaled = value * self.per_kn
        return number(scaled, 2 if self is ForceUnit.KN and abs(scaled) < 10 else 1)


class BeamSketch(QWidget):
    """Beam with its supports, load, moment diagram and section."""

    def __init__(self) -> None:
        super().__init__()
        self.setFixedSize(452, 138)
        self.data: BeamInput | None = None
        self.load = 0.0
        """Design load of the combination that governs bending, kN/m."""
        self.unit = ForceUnit.KN
        self.setAccessibleName("Desenho da viga")

    def clear(self) -> None:
        self.data = None
        self.setAccessibleDescription("")
        self.setToolTip("")
        self.update()

    def show_beam(self, data: BeamInput, check: Check, unit: ForceUnit) -> None:
        """``check`` is the bending check, which gives the combination to draw."""
        self.data, self.unit = replace(data), unit
        self.load = next(step.result.value for step in check.steps if step.result.symbol == "q_d")
        self.setToolTip(f"Combinação que governa a flexão: {text.combination(check)}")
        self.setAccessibleDescription(
            f"Viga {text.option(data.supports).lower()} de {number(data.span)} metros"
        )
        self.update()

    def paintEvent(self, event) -> None:
        if self.data is None:
            return
        painter = QPainter(self)
        painter.setFont(theme.font(12))
        left, width, scale = 26.0, 296.0, 30.0
        length = width / scale
        drawing = Drawing(painter, scale, left, 36, background=theme.WINDOW)
        drawing.supports(self.data.supports, length)
        drawing.beam(length)
        middle = QPointF(left + width / 2, 8)
        if self.load:
            drawing.uniform_load(length, upwards=self.load < 0)
            shown = f"{self.unit.write(abs(self.load))} {self.unit.load}"
            drawing.text(middle, f"Carga de cálculo: {shown}")
            total = self.load * self.data.span**2
            moments = [total * value for value in moment_shape(self.data.supports)]
            box = QRectF(left, 72, width, 36)

            def write(value: float) -> str:
                sign = "+" if value > 0 else "\u2212"
                return f"{sign}{self.unit.write(abs(value))} {self.unit.moment}"

            moment_diagram(painter, box, moments, write)
        drawing.dimension(0, length, -3.13, f"{number(self.data.span, 2)} m")
        self._draw_section(painter, drawing)

    def _draw_section(self, painter: QPainter, drawing: Drawing) -> None:
        width = self.data.width
        height = width if self.data.circular else self.data.height
        scale = min(86 / height, 58 / width)
        box = QRectF(0, 0, width * scale, height * scale)
        box.moveCenter(QPointF(382, 61))
        shape = section_shape(box, circular=self.data.circular)
        end_grain(painter, shape, max(min(box.width(), box.height()) / 5.2, 3.5))
        below = QPointF(box.center().x(), box.bottom() + 11)
        if self.data.circular:
            drawing.text(below, f"Ø {number(width)} cm")
            return
        drawing.text(below, f"{number(width)} cm")
        drawing.text(QPointF(box.right() + 4, box.center().y()), f"{number(height)} cm", side=1)


class BeamDialog(QDialog):
    def __init__(self, parent: QWidget | None = None, data: BeamInput | None = None) -> None:
        super().__init__(parent)
        self.data = data or BeamInput()
        self.report: Report | None = None
        self.unit = ForceUnit.KN
        self.setWindowTitle("Verificação rápida: viga")
        self.setFixedSize(*_SIZE)
        self.setFont(theme.font())

        body = QHBoxLayout()
        body.setSpacing(12)
        left, right = QVBoxLayout(), QVBoxLayout()
        left.setSpacing(3)
        right.setSpacing(6)
        for part in (self._support_box(), self._member_box(), self._load_box(), self._limit_box()):
            left.addWidget(part)
        left.addStretch(1)
        right.addLayout(self._header())
        right.addWidget(self._result_table())
        right.addLayout(self._details(), 1)
        holder = QWidget()
        holder.setFixedWidth(348)
        holder.setLayout(left)
        left.setContentsMargins(0, 0, 0, 0)
        body.addWidget(holder)
        body.addLayout(right, 1)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 6, 12, 8)
        layout.addLayout(body, 1)
        layout.addLayout(self._footer())
        QShortcut(QKeySequence.StandardKey.Close, self, self.close)
        self._refresh_loads()
        self.recalculate()
        self.supports.checkedButton().setFocus()

    # Input

    def _support_box(self) -> QWidget:
        box = group("Vínculos")
        row = QHBoxLayout(box)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(5)
        self.supports = QButtonGroup(self)
        for supports in Supports:
            button = SupportButton(supports)
            button.setChecked(supports is self.data.supports)
            self.supports.addButton(button)
            row.addWidget(button)
        self.supports.buttonClicked.connect(self.recalculate)
        return box

    def _member_box(self) -> QWidget:
        data = self.data
        box = group("Peça")
        grid = _grid(box)
        self.name = QLineEdit(data.name)
        self.name.setFixedWidth(82)
        self.shape = _combo(["Retangular", "Circular"], 92)
        self.shape.setCurrentIndex(int(data.circular))
        self.width_ = NumberField(data.width, _between(0.5, 500))
        self.height_ = NumberField(data.height, _between(0.5, 500))
        self.span = NumberField(data.span, _between(0.05, 200))
        self.timber = _combo(list(TIMBERS), 92)
        self.timber.setCurrentText(data.timber)
        self.moisture = _combo([f"Classe {number_}" for number_ in range(1, 5)], 92)
        self.moisture.setCurrentIndex(data.moisture - 1)
        self.moisture.setToolTip("Classe de umidade da NBR 7190-1, Tabela 1")
        self._width_label = label("Largura (cm)", self.width_)
        self._span_label = label("Vão (m)", self.span)
        cells = [
            [(label("Nome", self.name), self.name), (label("Seção", self.shape), self.shape)],
            [(self._width_label, self.width_), (label("Madeira", self.timber), self.timber)],
            [
                (label("Altura (cm)", self.height_), self.height_),
                (label("Umidade", self.moisture), self.moisture),
            ],
            [(self._span_label, self.span)],
        ]
        _fill(grid, cells)
        self.name.textChanged.connect(self.recalculate)
        for field in (self.width_, self.height_, self.span):
            field.textChanged.connect(self.recalculate)
        for combo in (self.shape, self.timber, self.moisture):
            combo.currentIndexChanged.connect(self.recalculate)
        return box

    def _load_box(self) -> QWidget:
        box = group("Cargas distribuídas")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(5)
        self.loads = QTableWidget(0, 3)
        self.loads.setFont(theme.font())
        self.loads.setFixedHeight(114)
        _set_up_table(self.loads)
        header = self.loads.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.loads.setColumnWidth(1, 84)
        self.loads.setColumnWidth(2, 62)
        self.loads.itemDoubleClicked.connect(self.edit_load)
        self.loads.itemSelectionChanged.connect(self._refresh_load_buttons)
        layout.addWidget(self.loads)
        row = QHBoxLayout()
        row.setSpacing(6)
        self.add_button = QPushButton("Adicionar")
        self.edit_button = QPushButton("Editar")
        self.remove_button = QPushButton("Excluir")
        for button, slot in (
            (self.add_button, self.add_load),
            (self.edit_button, self.edit_load),
            (self.remove_button, self.remove_load),
        ):
            button.setFont(theme.font())
            button.setAutoDefault(False)
            button.clicked.connect(slot)
            row.addWidget(button)
        row.addStretch(1)
        layout.addLayout(row)
        self.grouped = QCheckBox("Permanentes agrupadas, γ = 1,35")
        self.grouped.setFont(theme.font())
        self.grouped.setToolTip("NBR 8681, Tabela 2: um só coeficiente para as ações permanentes")
        self.grouped.setChecked(self.data.grouped_permanent)
        self.grouped.toggled.connect(self.recalculate)
        layout.addWidget(self.grouped)
        return box

    def _limit_box(self) -> QWidget:
        data = self.data
        box = group("Apoios e limites")
        column = QVBoxLayout(box)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(4)
        self.bearing = NumberField(data.bearing, _between(0.1, 1000), optional=True, width=50)
        self.bearing.setPlaceholderText("–")
        self.camber = NumberField(data.camber, _between(0, 5000), width=50)
        self.bracing = NumberField(data.bracing, _between(0.01, 200), optional=True, width=50)
        self.bracing.setPlaceholderText("vão")
        self.limits = _combo(["Rígida", "Folgada"], 78)
        self.limits.setCurrentIndex(int(data.loose_limits))
        self.limits.setToolTip("Extremos das faixas de limite de flecha da NBR 7190-1, Tabela 21")
        for left, right in (
            (("Apoio (cm)", self.bearing), ("Contraflecha (mm)", self.camber)),
            (("Travas a cada (m)", self.bracing), ("Flecha", self.limits)),
        ):
            row = QHBoxLayout()
            row.setSpacing(6)
            first = label(*left)
            first.setFixedWidth(100)
            row.addWidget(first)
            row.addWidget(left[1])
            row.addStretch(1)
            row.addWidget(label(*right))
            row.addWidget(right[1])
            column.addLayout(row)
        self.free_end = QCheckBox("Ponta livre travada contra giro (6.5.6)")
        self.free_end.setFont(theme.font())
        self.free_end.setChecked(data.free_end_braced)
        column.addWidget(self.free_end)
        for field in (self.bearing, self.camber, self.bracing):
            field.textChanged.connect(self.recalculate)
        self.limits.currentIndexChanged.connect(self.recalculate)
        self.free_end.toggled.connect(self.recalculate)
        return box

    # Results

    def _header(self) -> QHBoxLayout:
        row = QHBoxLayout()
        column = QVBoxLayout()
        column.setSpacing(2)
        self.verdict = QLabel()
        self.verdict.setFont(theme.font(30, bold=True))
        self.governing = QLabel()
        self.governing.setFont(theme.font(14))
        self.governing.setWordWrap(True)
        self.warning = QLabel()
        self.warning.setFont(theme.font(13, bold=True))
        self.warning.setStyleSheet(f"color: {theme.FAIL}")
        self.warning.setWordWrap(True)
        column.addStretch(1)
        for part in (self.verdict, self.governing, self.warning):
            part.setTextFormat(Qt.TextFormat.PlainText)  # may hold names typed by the user
            column.addWidget(part)
        column.addStretch(1)
        self.sketch = BeamSketch()
        row.addLayout(column, 1)
        row.addWidget(self.sketch)
        return row

    def _result_table(self) -> QTableWidget:
        self.results = QTableWidget(0, 5)
        self.results.setFont(theme.font())
        self.results.setAccessibleName("Verificações")
        self.results.setHorizontalHeaderLabels(
            ["Verificação", "Item", "Pior combinação", "Valor / limite", "Aproveitamento"]
        )
        _set_up_table(self.results)
        header = self.results.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        for column, width in ((0, 146), (1, 46), (3, 112), (4, 152)):
            self.results.setColumnWidth(column, width)
        rows = self.results.verticalHeader()
        rows.setDefaultSectionSize(20)
        self.results.setFixedHeight(22 + _MOST_CHECKS * 20 + 2)
        self.results.setItemDelegate(ColourDelegate(self.results))
        self.results.setItemDelegateForColumn(4, UtilisationDelegate(self.results))
        self.results.itemSelectionChanged.connect(self._show_calculation)
        return self.results

    def _details(self) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        self.calculation_box = group("Conta")
        self.omission_box = group("Você ainda precisa verificar")
        self.calculation = _browser("Conta da verificação escolhida")
        self.omissions = _browser("Você ainda precisa verificar")
        self.omissions.document().setIndentWidth(12)
        for box, browser, stretch in (
            (self.calculation_box, self.calculation, 1),
            (self.omission_box, self.omissions, 1),
        ):
            layout = QVBoxLayout(box)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.addWidget(browser)
            box.setStyleSheet(f"QGroupBox {{ background: {theme.PANEL}; }}")
            row.addWidget(box, stretch)
        return row

    def _footer(self) -> QHBoxLayout:
        row = QHBoxLayout()
        self.units = _combo([unit.label for unit in ForceUnit], 110)
        self.units.currentIndexChanged.connect(self._change_unit)
        row.addWidget(label("Unidades", self.units))
        row.addWidget(self.units)
        row.addStretch(1)
        self.pdf_button = QPushButton("Gerar PDF")
        self.pdf_button.setEnabled(False)
        self.pdf_button.setToolTip("Em breve, nesta mesma versão")
        close = QPushButton("Fechar")
        for button in (self.pdf_button, close):
            button.setFont(theme.font())
            button.setAutoDefault(False)
            button.setMinimumWidth(92)
            row.addWidget(button)
        close.clicked.connect(self.close)
        return row

    # Loads

    def add_load(self) -> None:
        dialog = LoadDialog(self, None, self.unit.load, self.unit.per_kn)
        if dialog.exec():
            self.data.loads.append(dialog.load())
            self._refresh_loads(len(self.data.loads))
            self.recalculate()

    def edit_load(self) -> None:
        index = self.loads.currentRow() - 1  # the first row is the self-weight
        if index < 0:
            return
        load = self.data.loads[index]
        dialog = LoadDialog(self, load, self.unit.load, self.unit.per_kn)
        if dialog.exec():
            self.data.loads[index] = dialog.load()
            self._refresh_loads(index + 1)
            self.recalculate()

    def remove_load(self) -> None:
        index = self.loads.currentRow() - 1
        if index < 0:
            return
        del self.data.loads[index]
        self._refresh_loads(min(index + 1, len(self.data.loads)))
        self.recalculate()

    def _change_unit(self, index: int) -> None:
        self.unit = list(ForceUnit)[index]
        self._refresh_loads(self.loads.currentRow())
        self.recalculate()

    def _refresh_loads(self, selected: int = 0) -> None:
        with QSignalBlocker(self.loads):
            self.loads.setHorizontalHeaderLabels(["Ação", "Tipo", self.unit.load])
            self.loads.setRowCount(1 + len(self.data.loads))
            rows = [("Peso próprio", "Permanente", None)]
            rows += [
                (load.name, "Permanente" if load.permanent else "Variável", load.value)
                for load in self.data.loads
            ]
            for row, (name, kind, value) in enumerate(rows):
                shown = "" if value is None else self.unit.write(value)
                for column, content in enumerate((name, kind, shown)):
                    self.loads.setItem(row, column, _cell(content, right=column == 2))
            self.loads.selectRow(selected)
        self._refresh_load_buttons()

    def _refresh_load_buttons(self) -> None:
        chosen = self.loads.currentRow() > 0
        self.edit_button.setEnabled(chosen)
        self.remove_button.setEnabled(chosen)

    # Calculation

    def recalculate(self, *_) -> None:
        """Reads the fields, checks the beam and shows the result."""
        self._enable_fields()
        fields = (self.width_, self.height_, self.span, self.bearing, self.camber, self.bracing)
        if not all(field.valid for field in fields if field.isEnabled()):
            self._show_problem("Corrija os campos em vermelho.")
            return
        self._read()
        self.loads.item(0, 2).setText(self.unit.write(self.data.self_weight))
        try:
            self.report = self.data.report()
        except InputError as error:
            self._show_problem(str(error))
            return
        self._show_report()

    def _enable_fields(self) -> None:
        supports = self.supports.checkedButton().supports
        circular = self.shape.currentIndex() == 1
        self.height_.setEnabled(not circular)
        self.bearing.setEnabled(supports.has_simple_support and not circular)
        self.free_end.setVisible(supports is Supports.CANTILEVER)
        self._width_label.setText("Diâmetro (cm)" if circular else "Largura (cm)")
        self._span_label.setText("Balanço (m)" if supports is Supports.CANTILEVER else "Vão (m)")

    def _read(self) -> None:
        data = self.data
        data.name = self.name.text().strip()
        data.supports = self.supports.checkedButton().supports
        data.circular = self.shape.currentIndex() == 1
        data.width = self.width_.value()
        if self.height_.valid:
            data.height = self.height_.value()
        data.span = self.span.value()
        data.timber = self.timber.currentText()
        data.moisture = self.moisture.currentIndex() + 1
        data.grouped_permanent = self.grouped.isChecked()
        data.bearing = self.bearing.value() if self.bearing.isEnabled() else None
        data.bracing = self.bracing.value()
        data.camber = self.camber.value()
        data.loose_limits = self.limits.currentIndex() == 1
        data.free_end_braced = self.free_end.isChecked()

    def _show_problem(self, message: str) -> None:
        self.report = None
        self.verdict.setText("Sem resultado")
        self.verdict.setStyleSheet(f"color: {theme.MUTED}")
        self.governing.setText(message)
        self.warning.hide()
        self.results.setRowCount(0)
        self.calculation_box.setTitle("Conta")
        self.calculation.clear()
        self.omissions.clear()
        self.sketch.clear()

    def _show_report(self) -> None:
        report = self.report
        self.verdict.setText(text.verdict(report))
        self.verdict.setStyleSheet(f"color: {theme.INK if report.passes else theme.FAIL}")
        self.governing.setText(text.governing(report))
        unchecked = any(item.startswith("lateral stability") for item in report.not_checked)
        self.warning.setText("A estabilidade lateral não foi verificada.")
        self.warning.setVisible(unchecked)
        items = "".join(f"<li>{escape(text.omission(item))}</li>" for item in report.not_checked)
        self.omissions.setHtml(f'<ul style="margin: 0">{items}</ul>')

        checks = sorted(report.checks, key=lambda check: -check.ratio)
        with QSignalBlocker(self.results):
            self.results.setRowCount(len(checks))
            for row, check in enumerate(checks):
                self._write_check(row, check)
            self.results.selectRow(0)
        self._checks = checks
        self._show_calculation()
        self.sketch.show_beam(self.data, report["bending"], self.unit)

    def _write_check(self, row: int, check: Check) -> None:
        contents = (
            text.check_name(check.name),
            check.clause.rpartition(", ")[2],
            text.combination(check, short=True) or "–",
            text.demand_and_limit(check),
            "",
        )
        for column, content in enumerate(contents):
            item = _cell(content, right=column == 3)
            if not check.passes:
                item.setForeground(QColor(theme.FAIL))
            if column == 2:
                item.setToolTip(text.combination(check))
            self.results.setItem(row, column, item)
        item = self.results.item(row, 4)
        item.setData(RATIO_ROLE, check.ratio)
        item.setData(Qt.ItemDataRole.AccessibleTextRole, text.percentage(check.ratio))

    def _show_calculation(self) -> None:
        row = self.results.currentRow()
        if self.report is None or row < 0:
            return
        check = self._checks[row]
        self.calculation_box.setTitle(f"Conta: {text.check_name(check.name).lower()}")
        lines = "".join(
            f'<tr><td style="padding-right: 10px">{escape(name)}</td>'
            f'<td align="right" style="white-space: nowrap">{calculation}</td></tr>'
            for name, calculation in text.summary_steps(check)
        )
        self.calculation.setHtml(
            f'<table width="100%" cellspacing="0" cellpadding="1">{lines}</table>'
        )


def _between(lowest: float, highest: float) -> Callable[[float], bool]:
    """Range of a field. Wide enough for any real beam, and the calculation holds in it."""
    return lambda value: lowest <= value <= highest


def _combo(items: list[str], width: int) -> QComboBox:
    combo = QComboBox()
    combo.addItems(items)
    combo.setFont(theme.font())
    combo.setFixedWidth(width)
    return combo


def _browser(name: str) -> QTextBrowser:
    browser = QTextBrowser()
    browser.setFont(theme.font())
    browser.setAccessibleName(name)
    browser.document().setDocumentMargin(1)
    browser.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    return browser


def _grid(box: QWidget) -> QGridLayout:
    grid = QGridLayout(box)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(6)
    grid.setVerticalSpacing(4)
    grid.setColumnStretch(1, 1)
    return grid


def _fill(grid: QGridLayout, rows: list[list[tuple[QLabel, QWidget]]]) -> None:
    right = Qt.AlignmentFlag.AlignRight
    for row, cells in enumerate(rows):
        for column, (text_, control) in enumerate(cells):
            control.setFont(theme.font())
            grid.addWidget(text_, row, 2 * column)
            grid.addWidget(control, row, 2 * column + 1, right)


def _set_up_table(table: QTableWidget) -> None:
    table.verticalHeader().hide()
    table.verticalHeader().setDefaultSectionSize(22)
    table.horizontalHeader().setFixedHeight(22)
    table.horizontalHeader().setFont(theme.font(bold=True))
    table.horizontalHeader().setDefaultAlignment(
        Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
    )
    table.horizontalHeader().setHighlightSections(False)
    table.setShowGrid(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)


def _cell(content: str, *, right: bool = False) -> QTableWidgetItem:
    item = QTableWidgetItem(content)
    side = Qt.AlignmentFlag.AlignRight if right else Qt.AlignmentFlag.AlignLeft
    item.setTextAlignment(side | Qt.AlignmentFlag.AlignVCenter)
    return item
