"""Structural drawings: supports, loads, moment diagrams and timber sections.

Distances of the symbols are in cm of the original drawing, scaled by ``scale``.
Used by the window and, later, by the PDF report.
"""

from collections.abc import Callable, Sequence
from math import atan2, cos, hypot, radians, sin

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF

from strasio.app import theme
from strasio.core import Supports

_POINT = 0.03528
"""cm in a typographic point."""


class Drawing:
    """Draws with the origin at ``(x0, y0)`` pixels, x to the right and y up."""

    def __init__(
        self,
        painter: QPainter,
        scale: float,
        x0: float,
        y0: float,
        *,
        weight: float = 1.0,
        background: str = "#FFFFFF",
    ) -> None:
        self.painter, self.scale, self.x0, self.y0 = painter, scale, x0, y0
        self.weight, self.background = weight, QColor(background)
        self.ink = QColor(theme.INK)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

    def at(self, x: float, y: float) -> QPointF:
        return QPointF(self.x0 + x * self.scale, self.y0 - y * self.scale)

    def _pen(self, points: float, colour: QColor | None = None) -> QPen:
        width = max(points * _POINT * self.scale * self.weight, 0.8)
        pen = QPen(colour or self.ink, width)
        pen.setCapStyle(Qt.PenCapStyle.FlatCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return pen

    def line(self, x1, y1, x2, y2, points: float = 0.85, colour: QColor | None = None) -> None:
        self.painter.setPen(self._pen(points, colour))
        self.painter.drawLine(self.at(x1, y1), self.at(x2, y2))

    # Supports

    def pin(self, x: float) -> None:
        self._triangle(x)
        self._ground(x, -0.44)

    def roller(self, x: float) -> None:
        self._triangle(x)
        self.painter.setPen(self._pen(0.85))
        self.painter.setBrush(self.background)
        for side in (-0.125, 0.125):
            radius = 0.055 * self.scale
            self.painter.drawEllipse(self.at(x + side, -0.495), radius, radius)
        self._ground(x, -0.55)

    def wall(self, x: float, side: int) -> None:
        """Fixed end. ``side`` is 1 if the beam goes to the right and -1 to the left."""
        self.line(x, -0.62, x, 0.62)
        for step in range(9):
            y = -0.56 + 0.14 * step
            self.line(x, y, x - 0.13 * side, y - 0.11, 0.6)

    def _triangle(self, x: float) -> None:
        self.painter.setPen(self._pen(0.85))
        self.painter.setBrush(self.background)
        points = [self.at(x, 0), self.at(x - 0.255, -0.44), self.at(x + 0.255, -0.44)]
        self.painter.drawPolygon(QPolygonF(points))

    def _ground(self, x: float, y: float) -> None:
        self.line(x - 0.40, y, x + 0.40, y)
        for step in range(8):
            start = x - 0.33 + 0.095 * step
            self.line(start, y, start - 0.075, y - 0.12, 0.6)

    # Beam and loads

    def beam(self, length: float) -> None:
        self.line(0, 0, length, 0, 1.9)

    def supports(self, kind: Supports, length: float) -> None:
        """The four support cases of a beam that starts at the origin."""
        if kind is Supports.PINNED_PINNED:
            self.pin(0)
        else:
            self.wall(0, 1)
        if kind is Supports.FIXED_FIXED:
            self.wall(length, -1)
        elif kind.has_simple_support:
            self.roller(length)

    def head(self, x: float, y: float, angle: float) -> None:
        """Arrowhead with its tip at the point: 2.0 mm long and 1.45 mm wide."""
        along, across = QPointF(cos(angle), -sin(angle)), QPointF(sin(angle), cos(angle))
        tip = self.at(x, y)

        def place(back: float, side: float) -> QPointF:
            return tip - along * (back * self.scale) + across * (side * self.scale)

        shape = [tip, place(0.20, 0.0725), place(0.135, 0), place(0.20, -0.0725)]
        self.painter.setPen(Qt.PenStyle.NoPen)
        self.painter.setBrush(self.ink)
        self.painter.drawPolygon(QPolygonF(shape))

    def arrow(self, x1: float, y1: float, x2: float, y2: float) -> None:
        angle = atan2(y2 - y1, x2 - x1)
        self.line(x1, y1, x2 - 0.13 * cos(angle), y2 - 0.13 * sin(angle))
        self.head(x2, y2, angle)

    def uniform_load(self, length: float, *, upwards: bool = False, spaces: int = 12) -> None:
        self.line(0, 0.65, length, 0.65)
        for step in range(spaces + 1):
            x = length * step / spaces
            if upwards:
                self.arrow(x, 0.06, x, 0.65)
            else:
                self.arrow(x, 0.65, x, 0.035)

    def dimension(self, x1: float, x2: float, y: float, label: str) -> None:
        grey = QColor("#6B747D")
        for x in (x1, x2):
            self.line(x, y - 0.08, x, y + 0.08, 0.45, grey)
        middle = self.at((x1 + x2) / 2, y)
        half = (self.painter.fontMetrics().horizontalAdvance(label) / 2 + 5) / self.scale
        centre = (x1 + x2) / 2
        self.line(x1, y, centre - half, y, 0.45, grey)
        self.line(centre + half, y, x2, y, 0.45, grey)
        self.text(middle, label)

    def text(
        self, centre: QPointF, label: str, *, bold: bool = False, side: int = 0, colour: str = ""
    ) -> None:
        """Label centred at the point, or starting (1) or ending (-1) there."""
        painter = self.painter
        old = painter.font()
        painter.setFont(theme.font(old.pixelSize(), bold=bold))
        metrics = painter.fontMetrics()
        width, height = metrics.horizontalAdvance(label) + 4, metrics.height()
        left = centre.x() - (width / 2 if side == 0 else 2 if side == 1 else width - 2)
        painter.setPen(QColor(colour) if colour else self.ink)
        box = QRectF(left, centre.y() - height / 2, width, height)
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
        painter.setFont(old)

    def dot(self, point: QPointF, radius: float = 1.9) -> None:
        self.painter.setPen(Qt.PenStyle.NoPen)
        self.painter.setBrush(self.ink)
        self.painter.drawEllipse(point, radius, radius)


def moment_shape(supports: Supports, samples: int = 80) -> list[float]:
    """Moments along the span under a unit uniform load: positive when they sag.

    Coefficients of q L^2, with the same end moments as ``strasio.core.beam``.
    """
    result = []
    for step in range(samples + 1):
        x = step / samples
        simple = x * (1 - x) / 2
        if supports is Supports.PINNED_PINNED:
            result.append(simple)
        elif supports is Supports.CANTILEVER:
            result.append(-((1 - x) ** 2) / 2)
        elif supports is Supports.FIXED_FIXED:
            result.append(simple - 1 / 12)
        else:
            result.append(simple - (1 - x) / 8)
    return result


def moment_diagram(
    painter: QPainter, box: QRectF, moments: Sequence[float], write: Callable[[float], str]
) -> None:
    """Moment diagram on the tension side: positive below the axis, negative above.

    ``write`` turns a moment into its label. Labels the largest moment of each sign.
    """
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    highest, lowest = max(*moments, 0), min(*moments, 0)
    size = highest - lowest or 1
    axis = box.top() + box.height() * -lowest / size
    count = len(moments) - 1

    def place(index: int) -> QPointF:
        x = box.left() + box.width() * index / count
        return QPointF(x, axis + box.height() * moments[index] / size)

    curve = QPainterPath(QPointF(box.left(), axis))
    for index in range(count + 1):
        curve.lineTo(place(index))
    curve.lineTo(box.right(), axis)
    painter.fillPath(curve, QColor(theme.DIAGRAM))
    painter.setPen(QPen(QColor(theme.FIELD_LINE), 1))
    painter.drawLine(QPointF(box.left() - 7, axis), QPointF(box.right() + 7, axis))
    painter.setPen(QPen(QColor(theme.INK), 1.5))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(curve)

    drawing = Drawing(painter, 1, 0, 0)
    for extreme in (highest, lowest):
        if abs(extreme) <= 1e-9 * size:
            continue
        index = list(moments).index(extreme)
        point = place(index)
        drawing.dot(point)
        height = painter.fontMetrics().height()
        if 0 < index < count:
            # Inside the diagram if it fits there, otherwise beyond the curve.
            inside = abs(point.y() - axis) > 1.5 * height
            up = -1 if (extreme > 0) == inside else 1
            drawing.text(point + QPointF(0, up * height * 0.62), write(extreme), bold=True)
        else:
            up = -1 if extreme < 0 else 1
            side = 1 if index == 0 else -1
            shift = QPointF(6 * side, up * height * 0.3)
            drawing.text(point + shift, write(extreme), bold=True, side=side)


def end_grain(painter: QPainter, shape: QPainterPath, spacing: float) -> None:
    """Fills a section with wood: growth rings around a pith outside it, and short rays."""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    box = shape.boundingRect()
    painter.fillPath(shape, QColor(theme.WOOD))
    painter.save()
    painter.setClipPath(shape, Qt.ClipOperation.IntersectClip)
    pith = QPointF(box.left() + 0.36 * box.width(), box.bottom() + 0.30 * box.width())
    corners = (box.topLeft(), box.topRight())
    farthest = max(hypot(c.x() - pith.x(), c.y() - pith.y()) for c in corners)
    painter.setPen(QPen(QColor(theme.WOOD_GRAIN), 0.9))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    radius, step = 0.30 * box.width() + spacing / 2, 0
    while radius < farthest:
        painter.drawEllipse(pith, radius, radius)
        radius += spacing * (1, 0.72, 1.22, 0.86)[step % 4]
        step += 1
    painter.setPen(QPen(QColor(theme.WOOD_GRAIN), 0.7))
    for angle, start, end in (
        (97, 0.30, 0.44),
        (80, 0.52, 0.66),
        (101, 0.74, 0.90),
        (70, 0.2, 0.32),
    ):
        way = QPointF(cos(radians(angle)), -sin(radians(angle))) * farthest
        painter.drawLine(pith + way * start, pith + way * end)
    painter.restore()
    painter.setPen(QPen(QColor(theme.INK), 1.4))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawPath(shape)


def section_shape(box: QRectF, *, circular: bool) -> QPainterPath:
    path = QPainterPath()
    if circular:
        path.addEllipse(box)
    else:
        path.addRect(box)
    return path
