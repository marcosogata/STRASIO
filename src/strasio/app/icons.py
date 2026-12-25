"""Line icons of the toolbars, drawn on a 20 x 20 grid."""

from PySide6.QtCore import QByteArray, QSize
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from strasio.app import theme

_PATHS = {
    "new": "M4 2h7l4 4v12H4zM11 2v4h4",
    "open": "M2 16V4h5l2 2h8v3M2 16l3-7h14l-3 7z",
    "save": "M3 3h12l2 2v12H3zM6 3v5h7V3M6 17v-6h8v6",
    "undo": "M7 4L3 8l4 4M3 8h9a5 5 0 0 1 0 9H8",
    "redo": "M13 4l4 4-4 4M17 8H8a5 5 0 0 0 0 9h4",
    "zoom": "M9 3a6 6 0 1 0 0 12A6 6 0 0 0 9 3zM13.5 13.5L18 18",
    "fit": "M3 7V3h4M13 3h4v4M17 13v4h-4M7 17H3v-4M7 7h6v6H7z",
    "rotate": "M16 10a6 6 0 1 1-2-4.5M14 2v4h-4",
    "view": "M10 2l7 4v8l-7 4-7-4V6zM3 6l7 4 7-4M10 10v8",
    "run": "M5 3l11 7-11 7z",
    "select": "M5 3l10 8-5 1-2 5z",
    "node": "M10 7a3 3 0 1 0 0 6 3 3 0 0 0 0-6M10 2v5M10 13v5M2 10h5M13 10h5",
    "member": "M4 16L16 4M2.5 17.5h3v-3M14.5 5.5h3v-3",
    "support": "M10 3l4.5 8.5h-9zM3 11.5h14M6 11.5l-2.5 4M9.3 11.5l-2.5 4M12.6 11.5l-2.5 4"
    "M15.9 11.5l-2.5 4",
    "load": "M2.5 3h15M4 3v7.5M10 3v7.5M16 3v7.5M4 16l-1.7-5.5L4 11.6l1.7-1.1z"
    "M10 16l-1.7-5.5 1.7 1.1 1.7-1.1zM16 16l-1.7-5.5 1.7 1.1 1.7-1.1z",
    "beam": "M2 7h16v4H2zM4 11l-2 5h4zM16 11l-2 5h4z",
    "column": "M8 4h4v12H8zM4 17h12M4 3h12",
}


def icon(name: str, *, filled: bool = False) -> QIcon:
    """Icon in the normal and disabled colours."""
    result = QIcon()
    for mode, colour in ((QIcon.Mode.Normal, theme.INK), (QIcon.Mode.Disabled, "#9AA5AF")):
        fill = theme.ACTIVE if filled and mode is QIcon.Mode.Normal else "none"
        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 20">'
            f'<path d="{_PATHS[name]}" fill="{fill}" stroke="{colour}" stroke-width="1.5" '
            'stroke-linejoin="round"/></svg>'
        )
        renderer = QSvgRenderer(QByteArray(svg.encode()))
        for size in (20, 40):
            pixmap = QPixmap(QSize(size, size))
            pixmap.fill("transparent")
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()
            result.addPixmap(pixmap, mode)
    return result
