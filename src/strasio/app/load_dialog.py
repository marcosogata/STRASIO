"""Dialog to add or change a load."""

from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLineEdit,
    QWidget,
)

from strasio.app import theme
from strasio.app.beam_input import LoadInput
from strasio.app.widgets import NumberField, label
from strasio.codes.nbr8681 import PermanentType, VariableType
from strasio.core import LoadDuration
from strasio.text import option

_BUILDING_LOADS = (
    VariableType.RESIDENTIAL,
    VariableType.COMMERCIAL,
    VariableType.STORAGE_GARAGE_OR_ROOF,
    VariableType.WIND,
    VariableType.TEMPERATURE,
    VariableType.FOOTBRIDGE,
    VariableType.ROAD_BRIDGE,
    VariableType.RAILWAY_BRIDGE,
    VariableType.CRANE_RUNWAY,
    VariableType.SILO_OR_TANK,
)


class LoadDialog(QDialog):
    def __init__(
        self, parent: QWidget | None, load: LoadInput | None, unit: str, factor: float
    ) -> None:
        """``factor`` is how many of ``unit`` make 1 kN/m."""
        super().__init__(parent)
        self.setWindowTitle("Carga distribuída")
        self._factor = factor
        load = load or LoadInput("", 0, PermanentType.GENERAL_CONSTRUCTION)

        self.name = QLineEdit(load.name)
        self.name.setMinimumWidth(270)
        self.kind = QComboBox()
        self.kind.addItems(["Permanente", "Variável"])
        self.type = QComboBox()
        self.duration = QComboBox()
        for duration in LoadDuration:
            if duration is not LoadDuration.PERMANENT:
                self.duration.addItem(option(duration), duration)
        start = None if not load.name else round(load.value * factor, 10)
        self.value = NumberField(start, lambda value: 0 < abs(value) <= 1e6, width=80)
        self.value.setPlaceholderText(unit)

        self.kind.setCurrentIndex(0 if load.permanent else 1)
        self._fill_types()
        self.type.setCurrentIndex(self.type.findData(load.type))
        self.duration.setCurrentIndex(max(self.duration.findData(load.duration), 0))
        self.kind.currentIndexChanged.connect(self._fill_types)
        self.type.currentIndexChanged.connect(self._suggest_duration)

        grid = QGridLayout(self)
        self._duration_label = label("Duração", self.duration)
        rows = [
            (label("Nome", self.name), self.name),
            (label("Ação", self.kind), self.kind),
            (label("Tipo (NBR 8681)", self.type), self.type),
            (self._duration_label, self.duration),
            (label(f"Valor ({unit}), positivo para baixo", self.value), self.value),
        ]
        for row, (text, control) in enumerate(rows):
            control.setFont(theme.font())
            grid.addWidget(text, row, 0)
            grid.addWidget(control, row, 1)

        self.buttons = QDialogButtonBox()
        self.accept_button = self.buttons.addButton("OK", QDialogButtonBox.ButtonRole.AcceptRole)
        self.buttons.addButton("Cancelar", QDialogButtonBox.ButtonRole.RejectRole)
        self.accept_button.setDefault(True)
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        grid.addWidget(self.buttons, len(rows), 0, 1, 2)

        self.name.textChanged.connect(self._refresh)
        self.value.textChanged.connect(self._refresh)
        self._refresh()

    def load(self) -> LoadInput:
        return LoadInput(
            name=self.name.text().strip(),
            value=self.value.value() / self._factor,
            type=self.type.currentData(),
            duration=LoadDuration(self.duration.currentData()),  # Qt returns a plain text
        )

    def _fill_types(self) -> None:
        permanent = self.kind.currentIndex() == 0
        self.type.clear()
        for item in reversed(PermanentType) if permanent else _BUILDING_LOADS:
            self.type.addItem(option(item), item)
        self.duration.setEnabled(not permanent)

    def _suggest_duration(self) -> None:
        wind = self.type.currentData() is VariableType.WIND
        duration = LoadDuration.INSTANTANEOUS if wind else LoadDuration.LONG
        self.duration.setCurrentIndex(self.duration.findData(duration))

    def _refresh(self) -> None:
        self.accept_button.setEnabled(bool(self.name.text().strip()) and self.value.valid)
