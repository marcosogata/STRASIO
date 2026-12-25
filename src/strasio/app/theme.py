"""Colours, fonts and style of the window. See docs/marca for the brand."""

from importlib.resources import files

from PySide6.QtCore import QLocale, QSize
from PySide6.QtGui import QColor, QFont, QFontDatabase, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QApplication

FAMILY = "Sofia Sans Semi Condensed"
FONT_PIXELS = 13

INK = "#1E2833"
MUTED = "#4E5A65"
DISABLED = "#6B747D"
NAVY = "#143A5C"
BLUE = "#3C7DB4"
ACTIVE = "#9CC9EA"
SELECTED = "#DCEBF7"
DIAGRAM = "#CFE3F3"
WINDOW = "#EBEEF1"
PANEL = "#F5F7F9"
BUTTON = "#FAFBFC"
FIELD_LINE = "#87929C"
LINE = "#AEB8C1"
TABLE_LINE = "#DBE1E6"
HEADER = "#D5DCE3"
GRID = "#E0E5EA"
WOOD = "#E9C98F"
WOOD_SIDE = "#D7B273"
WOOD_TOP = "#F3DDB4"
WOOD_GRAIN = "#C08F45"
FAIL = "#B3261E"

_RESOURCES = files("strasio.app") / "resources"
_CHEVRON = str(_RESOURCES / "chevron.svg").replace("\\", "/")

_STYLE = f"""
QMainWindow, QDialog {{ background: {WINDOW}; }}
QWidget {{ color: {INK}; }}
QMenuBar {{ background: {BUTTON}; border-bottom: 1px solid {LINE}; }}
QMenuBar::item {{ padding: 4px 9px; background: transparent; }}
QMenuBar::item:selected {{ background: {ACTIVE}; }}
QMenu {{ background: white; border: 1px solid {INK}; padding: 4px 0; }}
QMenu::item {{ padding: 5px 34px 5px 14px; }}
QMenu::item:selected {{ background: {SELECTED}; }}
QMenu::item:disabled {{ color: {DISABLED}; }}
QMenu::separator {{ height: 1px; margin: 4px 0; background: {LINE}; }}
QToolBar {{ background: {WINDOW}; border: 0; spacing: 2px; padding: 3px 6px; }}
QToolBar#top {{ border-bottom: 1px solid {LINE}; }}
QToolBar#side {{ border-right: 1px solid {LINE}; }}
QToolBar::separator {{ width: 1px; margin: 5px 5px; background: {LINE}; }}
QToolButton {{ border: 1px solid transparent; padding: 3px; }}
QToolButton:hover {{ background: {SELECTED}; }}
QStatusBar {{ background: {WINDOW}; border-top: 1px solid {LINE}; }}
QStatusBar::item {{ border: 0; }}
QStatusBar QLabel {{ padding: 2px 8px; }}
QGroupBox {{ border: 1px solid {LINE}; margin-top: 8px; padding: 9px 9px 7px 9px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 9px; padding: 0 4px; }}
QLineEdit, QComboBox {{
    background: white; border: 1px solid {FIELD_LINE}; min-height: 21px; padding: 0 4px;
    selection-background-color: {BLUE};
}}
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {INK}; }}
QLineEdit[invalid="true"] {{ border: 1px solid {FAIL}; background: #FBEDEC; }}
QLineEdit:disabled, QComboBox:disabled {{ background: {WINDOW}; color: {DISABLED}; }}
QComboBox::drop-down {{ border: 0; width: 17px; }}
QComboBox::down-arrow {{ image: url("{_CHEVRON}"); width: 10px; height: 10px; }}
QComboBox QAbstractItemView {{ background: white; selection-background-color: {SELECTED};
    selection-color: {INK}; }}
QPushButton {{ background: {BUTTON}; border: 1px solid {INK}; min-height: 24px;
    padding: 0 14px; }}
QPushButton:hover {{ background: {SELECTED}; }}
QPushButton:focus {{ border: 2px solid {BLUE}; }}
QPushButton:disabled {{ color: {DISABLED}; border-color: {LINE}; }}
QPushButton:default {{ background: {ACTIVE}; font-weight: 600; }}
QTableWidget {{ background: white; border: 1px solid {FIELD_LINE}; gridline-color: {TABLE_LINE};
    selection-background-color: {SELECTED}; selection-color: {INK}; }}
QTableWidget::item {{ border-bottom: 1px solid {TABLE_LINE}; padding: 0 5px; }}
QTableWidget::item:selected {{ background: {SELECTED}; }}
QHeaderView::section {{ background: {HEADER}; border: 0; border-bottom: 1px solid {FIELD_LINE};
    padding: 3px 5px; }}
QTextBrowser {{ background: {PANEL}; border: 0; }}
QToolTip {{ background: white; color: {INK}; border: 1px solid {INK}; padding: 3px; }}
"""


def font(pixels: int = FONT_PIXELS, *, bold: bool = False) -> QFont:
    result = QFont(FAMILY)
    result.setPixelSize(pixels)
    result.setWeight(QFont.Weight.DemiBold if bold else QFont.Weight.Normal)
    return result


def apply(app: QApplication) -> None:
    """Fonts, colours, style and icon of the whole program."""
    for resource in (_RESOURCES / "fonts").iterdir():
        if resource.name.endswith(".ttf"):
            QFontDatabase.addApplicationFontFromData(resource.read_bytes())
    QLocale.setDefault(QLocale(QLocale.Language.Portuguese, QLocale.Country.Brazil))
    app.setStyle("Fusion")
    app.setApplicationName("STRASIO")
    app.setWindowIcon(icon())
    app.setFont(font())
    palette = QPalette()
    for role, colour in (
        (QPalette.ColorRole.Window, WINDOW),
        (QPalette.ColorRole.Base, "#FFFFFF"),
        (QPalette.ColorRole.AlternateBase, PANEL),
        (QPalette.ColorRole.Button, BUTTON),
        (QPalette.ColorRole.Text, INK),
        (QPalette.ColorRole.WindowText, INK),
        (QPalette.ColorRole.ButtonText, INK),
        (QPalette.ColorRole.Highlight, BLUE),
        (QPalette.ColorRole.HighlightedText, "#FFFFFF"),
        (QPalette.ColorRole.PlaceholderText, DISABLED),
    ):
        palette.setColor(role, QColor(colour))
    app.setPalette(palette)
    app.setStyleSheet(_STYLE)


def icon() -> QIcon:
    """The coloured logo on a white square."""
    renderer = QSvgRenderer((_RESOURCES / "strasio-icone.svg").read_bytes())
    result = QIcon()
    for size in (16, 20, 24, 32, 48, 64, 128, 256):
        pixmap = QPixmap(QSize(size, size))
        pixmap.fill(QColor("white"))
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        result.addPixmap(pixmap)
    return result
