"""One test for each problem that the review of the windows found."""

from concurrent.futures import Future
from dataclasses import replace

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from tests.ui.fake import MB, VIDEO, full, make_download
from tezload.core import events as ev
from tezload.core.models import (
    AfterAction,
    ErrorCode,
    LinkInfo,
    MediaFormat,
    RequestContext,
    Status,
)
from tezload.ui import system
from tezload.ui.widgets import Question

INFO = LinkInfo("https://example.com/files/a.zip", "a.zip", MB, True, 1, full("D"))


def questions(title: str) -> list[Question]:
    found = [w for w in QApplication.topLevelWidgets() if isinstance(w, Question)]
    return [w for w in found if w.isVisible() and w.windowTitle().startswith(title)]


def show(control, *items) -> None:
    for item in items:
        control.on_event(ev.DownloadAdded(item))
    control.model.flush()


@pytest.mark.parametrize("name", ["resume", "restart"])
def test_an_open_question_is_answered_before_the_start(window, control, service, name):
    show(control, make_download(700), make_download(701))
    control.on_event(ev.ConfirmDownload(700, INFO))
    window.table.select_id(700)
    getattr(window, f"do_{name}")()
    assert not service.named(name) and window._question[0] == 700
    window.table.select_id(701)
    getattr(window, f"do_{name}")()
    assert service.named(name) == [(701,)]


def test_a_started_download_is_never_refused_by_its_old_question(window, control, service):
    show(control, make_download(700), make_download(701))
    control.on_event(ev.ConfirmDownload(700, INFO))
    control.on_event(ev.ConfirmDownload(701, INFO))
    control.on_event(ev.StatusChanged(701, Status.PROBING))  # its question still waits
    control.on_event(ev.StatusChanged(700, Status.PROBING))
    assert window._question is None and not window._waiting
    assert not service.named("remove")


def test_the_window_for_a_video_shows_quality_and_size(window, control):
    picture = MediaFormat("299", "video", "mp4", 1080, 1920, 60, "avc1.64", size=100 * 1024**2)
    sound = MediaFormat("140", "audio", "m4a", audio_codec="mp4a.40.2", size=5 * 1024**2)
    show(control, make_download(700))
    info = replace(INFO, size=105 * 1024**2, formats=(picture, sound))
    control.on_event(ev.ConfirmDownload(700, info))
    dialog = window._question[1]
    assert dialog.quality.text() == "1080p60 · MP4 · H.264 + AAC"
    assert dialog.quality.width() >= dialog.quality.sizeHint().width()
    assert not dialog.quality.wordWrap()
    assert dialog.quality.accessibleName() == dialog.quality.text()
    assert dialog.quality.isVisible() and "105" in dialog.facts.text()
    assert "about" not in dialog.facts.text() and not dialog.more.isVisible()
    show(control, make_download(701))
    guess = replace(picture, size_is_guess=True)
    control.on_event(ev.ConfirmDownload(701, replace(info, formats=(guess, sound))))
    dialog.close_quietly()
    assert "about" in window._question[1].facts.text()


def test_a_late_size_reaches_the_open_and_the_waiting_question(window, control, service):
    show(control, make_download(700), make_download(701))
    unknown = replace(INFO, size=None)
    for number in (700, 701):
        control.on_event(ev.ConfirmDownload(number, unknown, checking=True))
    dialog = window._question[1]
    assert not dialog.quality.isVisible() and "not known" not in dialog.facts.text()
    dialog.name.setText("mine.zip")
    dialog.name.textEdited.emit("mine.zip")
    for number in (700, 701):
        control.on_event(ev.LinkChecked(number, replace(INFO, size=3 * 1024**2)))
    assert "3" in dialog.facts.text() and dialog.name.text() == "mine.zip"
    dialog.close_quietly()
    assert window._question[0] == 701 and "3" in window._question[1].facts.text()


def test_the_same_question_is_never_asked_twice(window, control):
    show(control, make_download(700))
    control.on_event(ev.FileChangedOnServer(700))
    control.on_event(ev.FileChangedOnServer(700))
    window._question[1].buttons["restart"].click()
    assert window._question is None


def test_sign_out_closes_the_app(app, service, monkeypatch):
    left = []
    monkeypatch.setattr(app, "leave", left.append)
    app.session_ends()
    assert left == [0] and service.stopped == 1
    assert not app.window.isVisible() and not app.tray.icon.isVisible()


def test_exit_says_what_is_lost(window, control):
    for item in control.model.rows.values():
        item.item.status, item.speed = Status.PAUSED, 0
    left = []
    window.exit_wanted.connect(lambda: left.append(1))
    show(control, make_download(-5, status=Status.PAUSED))
    window.do_exit()
    (question,) = questions("Exit")
    text = " ".join(w.text() for w in question.findChildren(type(window.notice.text)))
    assert "will be lost" in text and "continue them later" not in text and not left
    question.close()
    control.on_event(ev.DownloadRemoved(-5))
    control.on_event(ev.ChooseLinks((("https://a.example/1.zip", "t"),), RequestContext()))
    window.do_exit()
    question = questions("Exit")[-1]
    question.buttons["yes"].click()
    assert left == [1]


def test_details_offer_resume_and_restart_asks(window, control, service):
    lost = make_download(
        700,
        status=Status.FAILED,
        error_code=ErrorCode.NETWORK,
        error_text="x",
        done_bytes=9 * MB,
        resumable=True,
    )
    show(control, lost, replace(lost, id=701, error_code=ErrorCode.CHECKSUM))
    window.table.select_id(700)
    window.details.notice.action.click()
    assert service.named("resume") == [(700,)]
    window.table.select_id(701)
    window.details.notice.action.click()
    assert not service.named("restart")
    questions("Restart")[0].buttons["yes"].click()
    assert service.named("restart") == [(701,)]


def test_the_countdown_can_be_cancelled_over_another_question(window, control, service):
    show(control, make_download(700))
    window.table.select_id(700)
    window.do_remove()
    control.on_event(ev.FinishCountdown(AfterAction.SHUTDOWN, 60))
    dialog = window._finish
    assert QApplication.activeModalWidget() is dialog
    QTest.mouseClick(dialog.stop, Qt.MouseButton.LeftButton)
    assert service.named("cancel_finish") == [()]


def test_questions_do_not_hide_with_the_main_window(window, control):
    show(control, make_download(700), make_download(701))
    control.on_event(ev.ConfirmDownload(700, INFO))
    dialog = window._question[1]
    assert dialog.parent() is None
    dialog.showMinimized()
    control.on_event(ev.ConfirmDownload(701, INFO))  # the open question comes back
    assert window._question[1] is dialog and not dialog.isMinimized()


def test_the_speed_limit_is_for_the_chosen_download(window, control, service):
    show(control, make_download(700), make_download(701))
    window.table.select_id(700)
    window.do_limit()
    window.table.select_id(701)
    window.do_limit()
    dialog = window.dialogs["limit"]
    dialog.box.setValue(100)
    dialog._save()
    assert service.named("set_speed_limit") == [(100 * 1024, 701)]


@pytest.mark.parametrize("late", [False, True])
def test_a_new_video_link_replaces_the_running_check(qtbot, window, service, late):
    """`late`: the first answer is already on its way, so it cannot be cancelled any more."""
    first, second = Future(), Future()
    service.answers["probe_media"] = first
    window.open_video("https://video.example/a")
    if late:
        first.set_result(replace(VIDEO, title="First"))
    service.answers["probe_media"] = second
    window.open_video("https://video.example/b")
    assert first.cancelled() is not late
    dialog = window.dialogs["video"]
    qtbot.wait(50)
    assert dialog._probe is second and not dialog.title.text()
    second.set_result(replace(VIDEO, title="Second"))
    qtbot.waitUntil(lambda: dialog._probe is None)
    assert dialog.title.text().startswith("Second") and dialog.url.text().endswith("/b")


def test_a_video_needs_a_full_folder(qtbot, window, service):
    window.open_video("https://video.example/a")
    dialog = window.dialogs["video"]
    qtbot.waitUntil(lambda: dialog.now.isVisible() and dialog.now.isEnabled())
    dialog.folder.set_path("Videos")
    dialog.now.click()
    assert not service.named("add_media") and dialog.notice.isVisible()


def test_a_second_link_is_not_dropped(window):
    window.open_add("https://example.com/1.zip")
    window.open_add("https://example.com/2.zip")
    links = {d.url.text() for name, d in window.dialogs.items() if name.startswith("add")}
    assert links == {"https://example.com/1.zip", "https://example.com/2.zip"}


def test_a_found_threat_is_not_opened_without_a_question(qtbot, window, control, safe_ui):
    show(control, make_download(700, "a.pdf", status=Status.COMPLETED))
    control.on_event(ev.ScanFinished(700, False, "x"))
    window.table.select_id(700)
    window.do_open()
    assert not safe_ui
    questions("Open")[0].buttons["yes"].click()
    qtbot.waitUntil(lambda: safe_ui == [full("Users", "Test", "Downloads", "TezLoad", "a.pdf")])


def test_an_unknown_program_is_not_opened_without_a_question(qtbot, window, control, monkeypatch):
    opened = []

    def open_path(path, sure=False):
        if not sure:
            raise system.NotSure
        opened.append(path)

    monkeypatch.setattr(system, "open_path", open_path)
    show(control, make_download(700, "a.exe", status=Status.COMPLETED))
    window.table.select_id(700)
    window.do_open()
    qtbot.waitUntil(lambda: bool(questions("Open")))
    assert not opened
    questions("Open")[0].buttons["yes"].click()
    qtbot.waitUntil(lambda: len(opened) == 1)


def test_deleting_shows_the_full_place(window, control):
    show(control, make_download(700, "a.pdf", status=Status.COMPLETED, save_dir=full("Other")))
    window.table.select_id(700)
    window.do_remove()
    texts = [w.text() for w in questions("Remove")[0].findChildren(type(window.notice.text))]
    assert any(full("Other", "a.pdf") in text for text in texts)
