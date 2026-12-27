"""The main window. Phase 0: an empty window. The download list arrives in Phase 2."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QMainWindow

from tezload.branding import APP_NAME, APP_VERSION


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1000, 640)
        label = QLabel(f"{APP_NAME} {APP_VERSION}", alignment=Qt.AlignmentFlag.AlignCenter)
        self.setCentralWidget(label)
