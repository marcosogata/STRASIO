"""Small controls shared by the dialogs."""

from collections.abc import Callable

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QGroupBox,
    QLabel,
    QLineEdit,
    QSizePolicy,
    QStyledItemDelegate,
    QWidget,
)

from strasio.app import theme
from strasio.app.drawing import Drawing
from strasio.core import Supports
from strasio.text import option

RATIO_ROLE = Qt.ItemDataRole.UserRole + 1


def group(title: str) -> QGroupBox:
    box = QGroupBox(title)
    box.setFont(theme.font(bold=True))
    return box


def label(text: str, buddy: QWidget | None = None) -> QLabel:
    result = QLabel(text)
    result.setFont(theme.font())
    if buddy is not None:
        result.setBuddy(buddy)
        buddy.setAccessibleName(text)
    return result


def parse_number(text: str) -> float:
    """Number typed by the user, with comma or point as decimal mark."""
    cleaned = text.strip().replace(" ", "").replace("\u00a0", "")
    if "," in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    value = float(cleaned)
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError(text)
    return value


def write_number(value: float) -> str:
    """Number for a field, without useless zeros."""
    return f"{value:.10g}".replace(".", ",")


class NumberField(QLineEdit):
    """Field for a number. Shows a red border when the text is not valid."""

    def __init__(
        self,
        value: float | None,
        accepts: Callable[[float], bool],
        *,
        optional: bool = False,
        width: int = 60,
    ) -> None:
        super().__init__("" if value is None else write_number(value))
        self._accepts, self._optional = accepts, optional
        self.setFont(theme.font())
        self.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.setFixedWidth(width)
        self.textChanged.connect(self._show_validity)

    @property
    def valid(self) -> bool:
        try:
            self.value()
        except ValueError:
            return False
        return True

    def value(self) -> float | None:
        """Number typed, or None if the field is optional and empty."""
        if self._optional and not self.text().strip():
            return None
        value = parse_number(self.text())
        if not self._accepts(value):
            raise ValueError(self.text())
        return value

    def _show_validity(self) -> None:
        self.setProperty("invalid", not self.valid)
        self.style().unpolish(self)
        self.style().polish(self)


class SupportButton(QAbstractButton):
    """Button with the drawing of a support case. Never narrower than its name."""

    FONT_PIXELS = 12

    def __init__(self, supports: Supports) -> None:
        super().__init__()
        self.supports = supports
        self.setCheckable(True)
        self.setText(option(supports))
        self.setAccessibleName(option(supports))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:
        name = QFontMetrics(theme.font(self.FONT_PIXELS, bold=True))
        return QSize(max(name.horizontalAdvance(self.text()) + 8, 58), 58)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        on = self.isChecked()
        background = theme.ACTIVE if on else "#FFFFFF"
        painter.fillRect(self.rect(), QColor(background))
        focused = self.hasFocus()
        painter.setPen(QPen(QColor(theme.INK if on or focused else theme.FIELD_LINE), 1))
        painter.drawRect(self.rect().adjusted(0, 0, -1, -1))
        if focused:
            painter.setPen(QPen(QColor(theme.BLUE), 1, Qt.PenStyle.DotLine))
            painter.drawRect(self.rect().adjusted(2, 2, -3, -3))
        length = 44 / 23
        left = (self.width() - 44) / 2
        drawing = Drawing(painter, 23, left, 19, weight=1.15, background=background)
        drawing.supports(self.supports, length)
        drawing.beam(length)
        painter.setFont(theme.font(self.FONT_PIXELS, bold=on))
        painter.setPen(QColor(theme.INK))
        box = QRectF(0, 38, self.width(), 18)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, self.text())


class UtilisationDelegate(QStyledItemDelegate):
    """Draws a utilisation as a tape measure from 0 to 150 %, with a mark at 100 %."""

    def paint(self, painter: QPainter, option_, index) -> None:
        super().paint(painter, option_, index)
        ratio = index.data(RATIO_ROLE)
        if ratio is None:
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        fails = ratio > 1
        ink = QColor(theme.INK)
        colour = QColor(theme.FAIL) if fails else ink
        cell = QRectF(option_.rect).adjusted(6, 0, -6, 0)
        text_width = 46
        width = cell.width() - text_width
        top, scale = cell.center().y() - 7, width / 150
        painter.fillRect(QRectF(cell.left(), top, width, 14), QColor(theme.BUTTON))
        bar = min(100 * ratio, 150) * scale
        painter.fillRect(QRectF(cell.left(), top + 2, bar, 6), colour)
        painter.setPen(QPen(ink, 1))
        for mark in range(10, 150, 10):
            if mark != 100:
                x = cell.left() + mark * scale
                painter.drawLine(x, top + 13, x, top + (6 if mark == 50 else 9))
        painter.drawLine(cell.left(), top + 13.5, cell.left() + width, top + 13.5)
        painter.setPen(QPen(colour, 2))
        painter.drawLine(cell.left() + 100 * scale, top, cell.left() + 100 * scale, top + 14)
        painter.setFont(theme.font(bold=fails))
        box = QRectF(cell.right() - text_width, cell.top(), text_width, cell.height())
        align = Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        painter.drawText(box, align, index.data(Qt.ItemDataRole.AccessibleTextRole))
        painter.restore()
