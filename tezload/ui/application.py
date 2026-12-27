"""Starts everything in the right order and stops it cleanly. Called by tezload/app.py."""

import ctypes
import logging
import os
import signal
import sys
import time

from PySide6.QtCore import QObject, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from tezload import config
from tezload.branding import APP_ID, APP_NAME, APP_VERSION
from tezload.ui import art, theme
from tezload.ui.bridge import Bridge
from tezload.ui.controller import Controller
from tezload.ui.i18n import set_language, tr
from tezload.ui.main_window import MainWindow
from tezload.ui.patterns import name_of
from tezload.ui.tray import Tray
from tezload.ui.widgets import Question

log = logging.getLogger(__name__)


class App(QObject):
    """The windows and the engine together. Tests give it a fake service and pipe."""

    leave = staticmethod(QApplication.exit)

    def __init__(self, bridge: Bridge, pipe=None, minimized: bool = False):
        super().__init__()
        self.bridge, self.pipe, self.minimized = bridge, pipe, minimized
        self.control = Controller(bridge)
        self.window = MainWindow(self.control)
        self.tray = Tray(self.control, self.window)
        self._stopped = False
        self._shown = False
        self.control.loaded.connect(self._first_show)
        self.control.settings_changed.connect(self._settings_changed)
        self.window.exit_wanted.connect(self.quit)
        QGuiApplication.clipboard().dataChanged.connect(self._clipboard_changed)
        theme.notifier.changed.connect(self.window.restyle)
        if pipe:
            pipe.show_requested.connect(self.window.show_up)

    def start(self) -> None:
        theme.apply("system")
        self.tray.start()
        if self.pipe and not self.pipe.start():
            self.window.show_error(tr("error.pipe"))
        self.control.load()
        # Never leave the user without a window, even if the engine does not answer.
        QTimer.singleShot(4000, self, self._first_show)

    def _first_show(self) -> None:
        if self._shown:
            return
        self._shown = True
        wizard = self.control.ready and not self.control.settings.wizard_done
        if not self.minimized or wizard:
            self.window.show_up()
        elif not self.window.can_hide:
            self.window.showMinimized()
        if wizard:
            self.window.do_wizard()

    def _settings_changed(self, old, new) -> None:
        # Saving the same look twice must not flicker.
        if new.theme != theme.wanted():
            theme.apply(new.theme)
        set_language(new.language)
        if old.language != new.language:
            self.window.retranslate()
            self.tray.retranslate()

    def _clipboard_changed(self) -> None:
        url = self.window.clipboard_changed()
        if url and not self.window.isActiveWindow():
            self.tray.offer_link(name_of(url), url)

    def quit(self) -> None:
        self.window.exiting = True
        self.tray.icon.hide()
        for widget in QApplication.topLevelWidgets():
            widget.hide()
        # exit() and not quit(): quit() closes every window first, and closing an "Add download"
        # question would refuse a download that the user has not answered yet.
        self.leave(0)

    def shut_down(self) -> None:
        """Pauses and saves everything. Safe to call twice."""
        if self._stopped:
            return
        self._stopped = True
        if self.pipe:
            self.pipe.stop()
        try:
            self.bridge.service.stop()
        finally:
            self.bridge.close()

    def session_ends(self) -> None:
        """Windows asks before it signs out or shuts down. The user can still stop that, and a
        window without an engine would be useless, so the whole app closes."""
        self.quit()
        self.shut_down()


def _engine():
    """Imported late, so that a second copy of the app can leave quickly."""
    from tezload.core.instance import AlreadyRunning
    from tezload.core.service import EngineService

    return EngineService, AlreadyRunning


def _show_running_app(tries: int = 1) -> bool:
    from tezload.ipc.pipe_server import ask_to_show

    for number in range(tries):
        if number:
            time.sleep(0.3)
        if ask_to_show():
            return True
    return False


def _message(title: str, text: str) -> None:
    theme.apply("system")
    question = Question(title, text, [("cancel", tr("button.close"), "primary")])
    question.exec()


def _end_on_signal(app: QApplication, ours: App) -> None:
    """Linux ends programs with a signal when the user signs out. Python only notices it while
    Python code runs, so a timer makes sure that this happens."""
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda *_: ours.quit())
    timer = QTimer(app, interval=300)
    timer.timeout.connect(lambda: None)
    timer.start()


def run(argv: list[str]) -> int:
    """argv: the arguments without the name of the program."""
    if _show_running_app():
        return 0
    if sys.platform == "win32":  # so the taskbar shows our icon and not the one of Python
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    if not config.WINDOWS:
        # Wayland does not let an app show or place its own window. TezLoad needs that when the
        # browser asks a question, so it uses the X11 way, which every Ubuntu desktop also has.
        os.environ.setdefault("QT_QPA_PLATFORM", "xcb;wayland")
    app = QApplication.instance() or QApplication([APP_NAME, *argv])
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(art.app_icon())
    app.setQuitOnLastWindowClosed(False)
    theme.setup(app)

    engine_service, already_running = _engine()
    bridge = Bridge()
    service = bridge.service = engine_service(bridge.emit_event)
    try:
        service.start()
    except already_running:
        # Another copy may still be starting, or the command line tool is working.
        if _show_running_app(tries=10):
            return 0
        _message(APP_NAME, tr("error.already_running"))
        return 1
    except Exception as err:
        log.error("The engine did not start: %s", type(err).__name__)
        _message(APP_NAME, tr("error.no_start"))
        return 1

    from tezload.ipc.pipe_server import PipeServer

    ours = App(bridge, PipeServer(service.browser_request), "--minimized" in argv)
    if not config.WINDOWS:
        _end_on_signal(app, ours)
        if config.is_packaged():  # also finds browsers that were installed after TezLoad
            bridge.call("register_browsers", fail=lambda err: None)
    app.commitDataRequest.connect(lambda _manager: ours.session_ends())
    try:
        ours.start()
        return app.exec()
    finally:
        ours.shut_down()
