"""Main window: menus, tools and the views where the 3D model will be drawn."""

from collections.abc import Callable
from math import cos, radians, sin

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QAction, QColor, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QToolBar,
    QToolButton,
    QWidget,
)

from strasio import __version__
from strasio.app import theme
from strasio.app.beam_dialog import BeamDialog
from strasio.app.icons import icon

_SIZE = (1366, 690)
_HINT = "Nenhuma estrutura aberta. Para conferir uma peça isolada, use Verificação rápida."
_LATER = "Em breve"

_ABOUT = f"""<p><b>STRASIO {__version__}</b><br>
STRuctural Analysis SuIte and Optimization</p>
<p>Programa livre, sob a licença GPL-3.0, sem garantia.
O nome e o logotipo não fazem parte dela.</p>
<p>O STRASIO apoia o trabalho do engenheiro ou arquiteto, que continua responsável pelo projeto.</p>
<p><a href="https://github.com/marcosogata/STRASIO">github.com/marcosogata/STRASIO</a></p>"""


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("STRASIO")
        self.resize(*_SIZE)
        self._build_actions()
        self._build_menus()
        self._build_toolbars()
        self._build_views()
        self.statusBar().setSizeGripEnabled(False)
        self.statusBar().addWidget(QLabel(_HINT))

    def _action(
        self, title: str, slot: Callable | None = None, *, key=None, image: str = ""
    ) -> QAction:
        """Action of the program. Without a slot it is shown, but disabled."""
        action = QAction(title, self)
        if image:
            action.setIcon(icon(image, filled=image in ("beam", "column")))
        if key:
            action.setShortcut(QKeySequence(key))
        if slot is None:
            action.setEnabled(False)
            action.setToolTip(f"{title}: {_LATER.lower()}")
        else:
            action.triggered.connect(lambda: slot())
        return action

    def _build_actions(self) -> None:
        self.check_beam = self._action("Viga", self.open_beam_dialog, key="Ctrl+1", image="beam")
        self.check_column = self._action("Pilar ou barra", image="column")
        self.quit = self._action("Sair", self.close, key="Ctrl+Q")
        self.about = self._action("Sobre o STRASIO", self.show_about)

    def _build_menus(self) -> None:
        bar = self.menuBar()
        file_menu = bar.addMenu("Arquivo")
        for title in ("Novo", "Abrir…", "Salvar"):
            file_menu.addAction(self._action(title))
        file_menu.addSeparator()
        file_menu.addAction(self.quit)
        for title in (
            "Editar",
            "Exibir",
            "Definir",
            "Desenhar",
            "Atribuir",
            "Analisar",
            "Resultados",
            "Dimensionar",
        ):
            bar.addMenu(title).menuAction().setEnabled(False)
        checks = bar.addMenu("Verificação rápida")
        checks.addAction(self.check_beam)
        checks.addAction(self.check_column)
        checks.addSeparator()
        checks.addAction(self._action("Ligação"))
        bar.addMenu("Ajuda").addAction(self.about)

    def _build_toolbars(self) -> None:
        top = self._toolbar("Ferramentas", "top", Qt.ToolBarArea.TopToolBarArea)
        groups = (
            (("Novo", "new"), ("Abrir", "open"), ("Salvar", "save")),
            (("Desfazer", "undo"), ("Refazer", "redo")),
            (("Ampliar", "zoom"), ("Enquadrar", "fit"), ("Girar", "rotate"), ("Vista 3D", "view")),
            (("Analisar", "run"),),
        )
        for tools in groups:
            for title, image in tools:
                top.addAction(self._action(title, image=image))
            top.addSeparator()
        for action in (self.check_beam, self.check_column):
            button = QToolButton()
            button.setDefaultAction(action)
            button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
            button.setFont(theme.font(bold=True))
            button.setStyleSheet(
                f"QToolButton {{ background: {theme.BUTTON}; border: 1px solid {theme.INK}; "
                f"padding: 2px 9px 2px 5px; margin-right: 6px; }}"
                f"QToolButton:hover {{ background: {theme.SELECTED}; }}"
                f"QToolButton:disabled {{ color: {theme.DISABLED}; border-color: {theme.LINE}; }}"
            )
            top.addWidget(button)
        side = self._toolbar("Desenho", "side", Qt.ToolBarArea.LeftToolBarArea)
        for title, image in (
            ("Selecionar", "select"),
            ("Desenhar nó", "node"),
            ("Desenhar barra", "member"),
            ("Atribuir vínculo", "support"),
            ("Atribuir carga", "load"),
        ):
            side.addAction(self._action(title, image=image))

    def _toolbar(self, title: str, name: str, area: Qt.ToolBarArea) -> QToolBar:
        bar = QToolBar(title)
        bar.setObjectName(name)
        bar.setMovable(False)
        bar.setIconSize(QSize(20, 20))
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.addToolBar(area, bar)
        return bar

    def _build_views(self) -> None:
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(4, 4, 4, 4)
        row.setSpacing(4)
        self.views = [ModelView("Plano X-Z, Y = 0", plane=True), ModelView("Vista 3D", plane=False)]
        for view in self.views:
            view.activated.connect(self._activate)
            row.addWidget(view)
        self._activate(self.views[1])
        self.setCentralWidget(holder)

    def _activate(self, chosen: "ModelView") -> None:
        for view in self.views:
            view.set_active(view is chosen)

    def open_beam_dialog(self) -> None:
        dialog = BeamDialog(self)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.open()

    def show_about(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Sobre o STRASIO")
        box.setIconPixmap(theme.icon().pixmap(64, 64))
        box.setText(_ABOUT)
        box.open()


class ModelView(QWidget):
    """Empty view of the model: grid and axes."""

    activated = Signal(QWidget)

    def __init__(self, title: str, *, plane: bool) -> None:
        super().__init__()
        self.title, self.plane, self._active = title, plane, False
        self.setAccessibleName(title)
        self.setMinimumSize(320, 240)

    def set_active(self, active: bool) -> None:
        self._active = active
        self.update()

    def mousePressEvent(self, event) -> None:
        self.activated.emit(self)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        area = QRectF(self.rect())
        painter.fillRect(area, QColor("white"))
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.plane:
            self._draw_plane(painter)
        else:
            self._draw_space(painter)
        head = QRectF(0, 0, area.width(), 22)
        painter.fillRect(head, QColor(theme.ACTIVE if self._active else theme.HEADER))
        painter.setFont(theme.font(12, bold=True))
        painter.setPen(QColor(theme.INK))
        painter.drawText(head.adjusted(8, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.title)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        painter.setPen(QColor(theme.INK if self._active else theme.LINE))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))

    def _draw_plane(self, painter: QPainter) -> None:
        painter.setPen(QPen(QColor(theme.GRID), 1))
        step, width, height = 48, self.width(), self.height()
        for x in range(step, width, step):
            painter.drawLine(x, 0, x, height)
        for y in range(height - step, 0, -step):
            painter.drawLine(0, y, width, y)
        origin = QPointF(step, height - 32)
        self._draw_axes(painter, origin, ((44, 0, "X"), (0, 44, "Z")))

    def _draw_space(self, painter: QPainter) -> None:
        # The grid of 12 m x 18 m fits the view with room for the axes.
        scale = min((self.width() - 150) / _project(12, 18, 0)[0], 27)
        origin = QPointF(90, self.height() - 190)

        def place(x: float, y: float) -> QPointF:
            across, up = _project(x, y, 0)
            return origin + QPointF(across * scale, -up * scale)

        painter.setPen(QPen(QColor("#CDD5DC"), 1))
        for x in range(0, 13, 3):
            painter.drawLine(place(x, 0), place(x, 18))
        for y in range(0, 19, 3):
            painter.drawLine(place(0, y), place(12, y))
        axes = [(*_project(*axis), name) for *axis, name in ((1, 0, 0, "X"), (0, 1, 0, "Y"))]
        axes.append((*_project(0, 0, 1), "Z"))
        self._draw_axes(painter, origin, tuple((50 * a, 50 * b, name) for a, b, name in axes))

    def _draw_axes(
        self, painter: QPainter, origin: QPointF, axes: tuple[tuple[float, float, str], ...]
    ) -> None:
        painter.setPen(QPen(QColor(theme.INK), 1.8))
        painter.setFont(theme.font(12, bold=True))
        for across, up, name in axes:
            end = QPointF(across, -up)
            painter.drawLine(origin, origin + end)
            box = QRectF(0, 0, 16, 16)
            box.moveCenter(origin + end * 1.24)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, name)


def _project(x: float, y: float, z: float) -> tuple[float, float]:
    """Direction on the screen of a point of the space: across and up."""
    turn, tilt = radians(38), radians(22)
    across = x * cos(turn) + y * sin(turn)
    depth = -x * sin(turn) + y * cos(turn)
    return across, z * cos(tilt) + depth * sin(tilt)
