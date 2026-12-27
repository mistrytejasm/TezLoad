"""The window of one download, and removing everything."""

import pytest
from PySide6.QtWidgets import QLabel

from tests.ui.fake import MB, full, make_download, make_segments
from tezload.branding import AUTHOR
from tezload.core import events as ev
from tezload.core.models import LinkInfo, OnDuplicate, Status
from tezload.ui.about import AboutDialog
from tezload.ui.model import Filter
from tezload.ui.widgets import Question

INFO = LinkInfo("https://example.com/files/file-0700.zip", "file-0700.zip", MB, True, 1, full("D"))


def asked(home) -> Question:
    return next(q for q in home.findChildren(Question) if q.isVisible())


def add(control, item_id=700, **values):
    control.on_event(ev.DownloadAdded(make_download(item_id, **values)))
    control.model.flush()


@pytest.fixture
def shown(window, control):
    add(control, status=Status.DOWNLOADING, resumable=True)
    window.show_progress(700)
    return window.progress[700]


def progress(control, part=0.5, speed=2 * MB):
    total = 50 * MB
    parts = tuple(make_segments(total, 4, part))
    control.on_event(ev.ProgressChanged(700, int(total * part), total, speed, 12, 4, parts))
    control.model.flush()


def test_it_shows_the_download_live(shown, control, window):
    progress(control)
    control.network_changed.emit(3 * MB)
    assert shown.percent.text() == "50%" and shown.windowTitle().startswith("50% · file-0700.zip")
    assert shown.bar.value() == 500
    facts = shown.details.values  # the full texts, because the test fonts are very wide
    assert facts["speed"].accessibleName() == "File speed: 2.0 MB/s"
    assert facts["network"].accessibleName().startswith("Network speed: 3.0 MB/s")
    assert shown.parts.rowCount() == 4 and shown.parts.item(0, 0).text() == "1"
    assert shown.parts.item(0, 2).text() == "12.5 MB"
    progress(control, 0.8)
    assert shown.percent.text() == "80%" and len(window.progress) == 1


def test_pause_continue_and_open(shown, control, service, safe_ui, qtbot):
    progress(control)
    shown.toggle.click()
    assert service.named("pause") == [(700,)]
    control.on_event(ev.StatusChanged(700, Status.PAUSED))
    control.model.flush()
    assert shown.toggle.text() == "Resume"
    shown.toggle.click()
    assert service.named("resume") == [(700,)]
    assert not shown.open.isVisible()
    control.on_event(ev.StatusChanged(700, Status.COMPLETED))
    control.model.flush()
    assert shown.percent.text() == "100%"
    assert shown.open.isVisible() and shown.folder.isVisible()
    assert not shown.toggle.isVisible() and not shown.remove.isVisible()
    assert not shown.parts.isVisible()
    shown.open.click()
    qtbot.waitUntil(lambda: any("file-0700.zip" in str(path) for path in safe_ui))


def test_closing_goes_on_and_cancel_asks(shown, control, service, window):
    shown.close()
    assert not window.progress and not service.named("pause") and not service.named("remove")
    window.show_progress(700)
    again = window.progress[700]
    again.remove.click()
    assert not service.named("remove")
    asked(again).buttons["remove"].click()
    assert service.named("remove") == [(700, False)]
    control.on_event(ev.DownloadRemoved(700))
    assert not window.progress


def test_unknown_size_and_hidden_parts(shown, control):
    control.on_event(ev.ProgressChanged(700, 3 * MB, None, MB, None, 1))
    control.model.flush()
    assert shown.bar.maximum() == 0 and shown.percent.text() == "3.0 MB"
    assert not shown.more.isVisible()  # there are no parts
    progress(control)
    try:
        shown.more.click()
        assert not shown.parts.isVisible() and shown.more.text() == "Show the parts"
    finally:
        type(shown).parts_shown = True


def test_it_opens_when_a_browser_download_is_confirmed(window, control, service, qtbot):
    service.answers["confirm"] = None
    for number, on in ((700, True), (701, False)):
        control.settings.show_progress = on
        add(control, number)
        control.on_event(ev.ConfirmDownload(number, INFO))
        window._question[1].now.click()
        qtbot.waitUntil(
            lambda number=number: [c[0].id for c in service.named("confirm")][-1:] == [number]
        )
        qtbot.waitUntil(lambda: window._question is None)
    assert list(window.progress) == [700]


def test_add_to_queue_opens_nothing(window, control, service, qtbot):
    service.answers["confirm"] = None
    add(control)
    control.on_event(ev.ConfirmDownload(700, INFO))
    window._question[1].later.click()
    qtbot.waitUntil(lambda: window._question is None)
    assert service.named("confirm")[0][1:] == (False, OnDuplicate.RENAME)
    assert not window.progress


def test_it_waits_until_the_list_knows_a_new_download(window, control, qtbot):
    window.open_add("https://example.com/new.zip")
    window.dialogs["add"].now.click()
    qtbot.waitUntil(lambda: "add" not in window.dialogs)
    assert not window.progress
    add(control, 99)  # the fake engine answers with this ID
    assert list(window.progress) == [99]


def test_a_browser_download_that_was_not_asked_about(window, control):
    add(control)
    control.on_event(ev.BrowserDownloadStarted(700))
    assert list(window.progress) == [700]


def test_remove_all_asks_and_can_delete_the_files(window, control, service):
    everything = set(control.model.rows)
    window.action("remove_all").trigger()
    ask = asked(window)
    assert not ask.box.isChecked() and "1" in ask.box.text()
    ask.buttons["cancel"].click()
    assert not service.named("remove")
    window.action("remove_all").trigger()
    ask = asked(window)
    ask.box.setChecked(True)
    ask.buttons["remove"].click()
    assert {call[0] for call in service.named("remove")} == everything
    assert all(call[1] for call in service.named("remove"))


def test_about_names_the_author_and_cuts_no_line(app, qtbot):
    dialog = AboutDialog()
    qtbot.addWidget(dialog)
    dialog.show()
    texts = [found for found in dialog.findChildren(QLabel) if found.text()]
    assert any(AUTHOR in found.text() for found in texts)
    assert all(found.height() >= found.fontMetrics().height() for found in texts)


def test_remove_all_follows_the_filter(window, control, service):
    control.model.set_filter(Filter(group="failed"))
    window.action("remove_all").trigger()
    asked(window).buttons["remove"].click()
    assert service.named("remove") == [(6, False)]
