"""The windows with the real engine, the real pipe and the local test server."""

import pytest

from tezload.core.models import Status
from tezload.core.service import EngineService
from tezload.ipc.pipe_server import PipeServer
from tezload.ui.application import App
from tezload.ui.bridge import Bridge


@pytest.fixture
def real(qtbot, tmp_path):
    bridge = Bridge()
    service = bridge.service = EngineService(bridge.emit_event, find_login=lambda origin: None)
    service.start()
    app = App(bridge, PipeServer(service.browser_request))
    app.start()
    qtbot.waitUntil(lambda: "wizard" in app.window.dialogs)  # a first start
    app.window.dialogs["wizard"].close()
    yield app
    app.quit()
    app.shut_down()


def test_from_the_add_dialog_to_a_finished_file(qtbot, real, server, tmp_path):
    server.add("/file.zip", size=3_000_000)
    window, control = real.window, real.control
    window.open_add(server.url("/file.zip"))
    dialog = window.dialogs["add"]
    qtbot.waitUntil(lambda: dialog._info is not None)
    dialog.folder.set_path(str(tmp_path / "out"))
    dialog.now.click()
    qtbot.waitUntil(lambda: "add" not in window.dialogs)
    qtbot.waitUntil(
        lambda: any(r.item.status is Status.COMPLETED for r in control.model.rows.values()),
        timeout=15000,
    )
    row = next(iter(control.model.rows.values()))
    assert (tmp_path / "out" / row.item.file_name).stat().st_size == row.item.total_bytes
    control.model.flush()
    window.table.select_id(row.item.id)
    assert window.action("open").isEnabled()
