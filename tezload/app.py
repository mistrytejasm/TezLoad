"""Starts the desktop app."""

import sys

from PySide6.QtWidgets import QApplication

from tezload.branding import APP_NAME, APP_VERSION
from tezload.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
