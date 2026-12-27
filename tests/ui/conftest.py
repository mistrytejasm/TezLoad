import sys

import pytest
from PySide6.QtCore import QCoreApplication, QEvent

from tests.ui.fake import FakeService, sample_downloads
from tezload.ui import i18n, system, theme
from tezload.ui.application import App
from tezload.ui.bridge import Bridge


@pytest.fixture(autouse=True)
def safe_ui(qapp, monkeypatch):
    """English, the light theme, and nothing outside the test is opened or changed."""
    qapp.setQuitOnLastWindowClosed(False)
    opened = []
    monkeypatch.setattr(system, "open_path", lambda path, sure=False: opened.append(path))
    monkeypatch.setattr(system, "show_in_folder", lambda *place: opened.append(place))
    problems = []
    monkeypatch.setattr(sys, "excepthook", lambda *info: problems.append(info))
    # Without a running app.exec(), a real exit() would end every later event loop at once.
    monkeypatch.setattr(App, "leave", staticmethod(lambda code: None))
    theme.setup(qapp)
    theme.apply("light")
    i18n.set_language("en")
    yield opened
    i18n.set_language("en")
    # Old windows would be restyled in every later test, which makes the tests slower and slower.
    for widget in qapp.topLevelWidgets():
        widget.hide()
        widget.deleteLater()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)


@pytest.fixture
def service():
    return FakeService(sample_downloads())


@pytest.fixture
def app(qtbot, service):
    """The real windows with a fake engine."""
    bridge = Bridge(service)
    ours = App(bridge)
    ours.start()
    qtbot.waitUntil(lambda: ours.control.ready)
    qtbot.waitUntil(ours.window.isVisible)
    yield ours
    from PySide6.QtWidgets import QApplication

    ours.window.exiting = True
    ours.tray.icon.hide()
    for widget in QApplication.topLevelWidgets():
        widget.hide()
    ours.shut_down()
    ours.window.deleteLater()


@pytest.fixture
def window(app):
    return app.window


@pytest.fixture
def control(app):
    return app.control
