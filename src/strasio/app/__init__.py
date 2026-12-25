"""Desktop window of STRASIO, in Portuguese. Needs PySide6."""


def main() -> int:
    """Open the program."""
    import sys

    from PySide6.QtWidgets import QApplication

    from strasio.app import theme
    from strasio.app.main_window import MainWindow

    app = QApplication(sys.argv)
    theme.apply(app)
    window = MainWindow()
    window.show()
    return app.exec()
