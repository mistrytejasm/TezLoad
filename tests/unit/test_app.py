import subprocess
import sys

from tezload.config import data_dir
from tezload.ui.bridge import Bridge
from tezload.ui.controller import Controller
from tezload.ui.main_window import MainWindow


def test_window_opens(qtbot):
    window = MainWindow(Controller(Bridge()))
    qtbot.addWidget(window)
    window.show()
    assert window.isVisible()
    assert window.windowTitle() == "TezLoad"


def test_tests_use_a_private_home(tmp_path):
    assert data_dir() == tmp_path / "home"


def test_engine_side_does_not_load_qt():
    code = (
        "import sys, tezload.core.events, tezload.ipc.protocol;"
        "sys.exit(any(m.startswith('PySide6') for m in sys.modules))"
    )
    assert subprocess.run([sys.executable, "-c", code]).returncode == 0
