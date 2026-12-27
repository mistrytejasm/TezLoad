import struct
import sys
import types

import pytest
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from tests.ui.fake import FakeService, full, make_download, sample_downloads
from tezload.core import events as ev
from tezload.core.instance import AlreadyRunning
from tezload.core.models import Settings, Status
from tezload.ui import application, art
from tezload.ui.application import App
from tezload.ui.bridge import Bridge
from tezload.ui.model import ids_from


class FakePipe(QObject):
    show_requested = Signal()
    made = []

    def __init__(self, handle, parent=None):
        super().__init__(parent)
        self.handle, self.events = handle, []
        FakePipe.made.append(self)

    def start(self):
        self.events.append("start")
        return True

    def stop(self):
        self.events.append("stop")


@pytest.fixture
def world(qapp, monkeypatch):
    """Everything outside the UI, replaced."""
    FakePipe.made = []
    state = types.SimpleNamespace(service=FakeService(sample_downloads()), running=[False])
    state.service.browser_request = lambda msg: None
    state.service.start = lambda: None

    def make(emit):
        state.service.emit = emit
        return state.service

    monkeypatch.setattr(application, "_engine", lambda: (make, AlreadyRunning))
    monkeypatch.setattr(application, "_show_running_app", lambda tries=1: state.running.pop(0))
    pipe = types.ModuleType("tezload.ipc.pipe_server")
    pipe.PipeServer = FakePipe
    monkeypatch.setitem(sys.modules, "tezload.ipc.pipe_server", pipe)
    monkeypatch.setattr(application.ctypes, "windll", None, raising=False)
    monkeypatch.setattr(application.sys, "platform", "test")
    return state


def main_windows():
    return [w for w in QApplication.topLevelWidgets() if type(w).__name__ == "MainWindow"]


def test_a_second_copy_shows_the_first_and_ends(world, monkeypatch):
    world.running[:] = [True]
    monkeypatch.setattr(application, "_engine", lambda: pytest.fail("must not start an engine"))
    assert application.run([]) == 0


def test_run_and_clean_exit(qtbot, world, monkeypatch):
    monkeypatch.setattr(App, "leave", staticmethod(QApplication.exit))
    seen = []

    def look():
        window = next(w for w in main_windows() if w.isVisible())
        seen.append(window.model.rowCount())
        world.service.emit(ev.ExitRequested())  # as from the engine thread

    QTimer.singleShot(500, look)
    assert application.run([]) == 0
    assert seen == [7]
    assert world.service.stopped == 1
    assert FakePipe.made[0].events == ["start", "stop"]


def test_the_engine_folder_is_in_use(world, monkeypatch):
    world.running[:] = [False, False]
    said = []
    monkeypatch.setattr(application, "_message", lambda title, text: said.append(text))

    def refuse():
        raise AlreadyRunning

    world.service.start = refuse
    assert application.run([]) == 1 and "already running" in said[0]
    world.running[:] = [False, True]  # the other copy was only starting
    assert application.run([]) == 0 and len(said) == 1


def test_minimized_start_stays_in_the_tray(qtbot):
    app = App(Bridge(FakeService()), minimized=True)
    app.tray.start = lambda: setattr(app.window, "can_hide", True)
    app.start()
    qtbot.waitUntil(lambda: app.control.ready)
    qtbot.wait(50)
    assert not app.window.isVisible()
    app.control.on_event(ev.ShowWindow())
    assert app.window.isVisible()
    app.quit()
    app.shut_down()
    app.shut_down()
    assert app.bridge.service.stopped == 1


def test_first_start_opens_the_wizard(qtbot):
    app = App(Bridge(FakeService(settings=Settings(download_dir=full("D")))), minimized=True)
    app.start()
    qtbot.waitUntil(lambda: "wizard" in app.window.dialogs)
    app.window.dialogs["wizard"].close()
    app.quit()
    app.shut_down()


def test_waiting_questions_are_not_refused_on_exit(qtbot, app, service):
    from tezload.core.models import LinkInfo

    info = LinkInfo("https://example.com/x.zip", "x.zip", 1, True, None, full("D"))
    app.control.on_event(ev.ConfirmDownload(3, info))
    app.quit()
    assert not service.named("remove")


def test_messages_come_together(qtbot, app, control, monkeypatch):
    said = []
    monkeypatch.setattr(app.tray.icon, "showMessage", lambda title, text, *_: said.append(text))
    control.on_event(ev.StatusChanged(1, Status.COMPLETED))
    app.tray._tell_ended()
    assert said == ["ubuntu-26.04-desktop-amd64.iso"]
    app.tray._clicked()
    assert app.window.table.selected_ids() == [1]
    control.on_event(ev.StatusChanged(4, Status.COMPLETED))
    control.on_event(ev.StatusChanged(7, Status.FAILED, "network", "The connection was lost"))
    app.tray._tell_ended()
    assert "Finished downloads: 1" in said[-1] and "Failed downloads: 1" in said[-1]
    control.settings.notifications = False
    control.on_event(ev.StatusChanged(5, Status.COMPLETED))
    app.tray._tell_ended()
    assert len(said) == 2


def test_scan_results(app, control):
    control.on_event(ev.ScanFinished(2, True, "No threats found"))
    assert not app.window.notice.isVisible()
    control.on_event(ev.ScanFinished(2, False, "Microsoft Defender found a threat in this file"))
    assert "threat" in app.window.notice.text.text()


def test_icon_files():
    data = (art.ICONS / "tezload.ico").read_bytes()
    count = struct.unpack("<HHH", data[:6])[2]
    sizes = {data[6 + 16 * i] or 256 for i in range(count)}
    assert {16, 24, 32, 48, 256} <= sizes
    for side in (16, 32, 48, 128):
        picture = QImage(str(art.ICONS / f"icon{side}.png"))
        assert (picture.width(), picture.height()) == (side, side)
        assert picture.pixelColor(0, 0).alpha() == 0


def test_every_icon_draws_something(qapp):
    for name in art.NAMES:
        picture = art.icon(name, "#000000").pixmap(24).toImage()
        used = sum(
            picture.pixelColor(x, y).alpha() > 100
            for x in range(picture.width())
            for y in range(picture.height())
        )
        assert used > 20, name


def test_private_downloads_have_negative_ids(qtbot, app, window, control, service, monkeypatch):
    from tezload.core.models import LinkInfo

    said = []
    monkeypatch.setattr(app.tray.icon, "showMessage", lambda *parts: said.append(str(parts)))
    for item_id in (-1, -2):
        control.on_event(ev.DownloadAdded(make_download(item_id, "secret.zip")))
    control.model.flush()
    window.table.select_id(-1)
    assert window.table.selected_ids() == [-1] and window.details.item_id == -1
    window.action("pause").trigger()
    assert service.named("pause") == [(-1,)]
    window.sidebar.select(("queue", 1))
    window.table.drop_ids([-1], 0)
    assert service.named("move")[0][0] == [-1]
    assert ids_from(control.model.mimeData([control.model.index(0, 0)])) == [control.model.view[0]]
    control.on_event(ev.StatusChanged(-1, Status.COMPLETED))
    app.tray._tell_ended()
    assert said and "secret" not in said[0]  # Windows keeps a history of notifications
    info = LinkInfo("https://example.com/secret.zip", "secret.zip", 1, True, None, full("D"))
    control.on_event(ev.ConfirmDownload(-2, info))
    dialog = window._question[1]
    dialog._open_more()
    assert not dialog.login.isVisible()
    dialog.close()
    assert service.named("remove") == [(-2, False)]
