import time
from dataclasses import replace

from PySide6.QtCore import QEvent, QPoint, Qt, QTimer
from PySide6.QtGui import QAction, QCloseEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QAbstractItemView,
    QAbstractSpinBox,
    QApplication,
    QComboBox,
    QLineEdit,
    QPlainTextEdit,
)

from tests.ui.fake import MB, full, make_download, make_segments
from tezload.core import events as ev
from tezload.core.models import (
    AfterAction,
    ErrorCode,
    LinkInfo,
    Queue,
    RequestContext,
    Status,
)
from tezload.ui import i18n
from tezload.ui import main_window as main_module
from tezload.ui.add_dialog import AddDialog
from tezload.ui.model import Column
from tezload.ui.widgets import Question


def question(window) -> Question:
    found = [w for w in window.findChildren(Question) if w.isVisible()]
    assert len(found) == 1
    return found[0]


def test_buttons_do_what_they_say(qtbot, window, service):
    window.table.select_id(5)
    qtbot.keyClick(window.table, Qt.Key.Key_Space)
    assert service.named("resume") == [(5,)]
    window.table.select_id(1)
    window.action("pause").trigger()
    assert service.named("pause") == [(1,)]
    window.action("pause_all").trigger()
    window.action("resume_all").trigger()
    assert service.named("pause_all") and service.named("resume_all")


def test_actions_fit_the_selection(window):
    window.table.select_id(2)  # finished
    on = {name for name, action in window.actions_by_name.items() if action.isEnabled()}
    assert {"open", "open_folder", "remove", "restart", "properties"} <= on
    assert not {"pause", "resume", "new_link", "move_up", "queue_start"} & on
    window.table.select_id(1)  # running
    assert window.action("pause").isEnabled()
    assert not window.action("resume").isEnabled()
    assert not window.action("properties").isEnabled()


def test_enter_opens_a_finished_file(qtbot, window, safe_ui):
    window.table.select_id(2)
    qtbot.keyClick(window.table, Qt.Key.Key_Return)
    qtbot.waitUntil(lambda: len(safe_ui) == 1)
    assert safe_ui[0].endswith("lecture-notes-operating-systems.pdf")
    window.action("open_folder").trigger()
    qtbot.waitUntil(lambda: len(safe_ui) == 2)


def test_remove_asks_and_never_deletes_files_by_default(window, service):
    window.table.select_id(2)
    window.action("remove").trigger()
    ask = question(window)
    assert not ask.box.isChecked() and ask.buttons["cancel"].isDefault()
    ask.close()
    assert not service.named("remove")
    window.action("remove").trigger()
    question(window).buttons["remove"].click()
    assert service.named("remove") == [(2, False)]
    window.action("remove").trigger()
    ask = question(window)
    ask.box.setChecked(True)
    ask.buttons["remove"].click()
    assert service.named("remove")[-1] == (2, True)


def test_an_unfinished_download_has_no_file_to_delete(window):
    window.table.select_id(5)
    window.action("remove").trigger()
    ask = question(window)
    assert not ask.box.isVisible()
    ask.close()


def test_restart_asks_when_bytes_would_be_lost(window, service):
    window.table.select_id(5)
    window.action("restart").trigger()
    assert not service.named("restart")
    question(window).buttons["yes"].click()
    assert service.named("restart") == [(5,)]


def test_sidebar_filters_and_queue_order(window, service):
    window.sidebar.select(("category", 4))
    assert set(window.model.view) == {4, 7}
    window.sidebar.select(("group", "failed"))
    assert window.model.view == [6]
    assert window.status_filter.currentData() == "failed"
    window.sidebar.select(("group", "all"))
    window.sidebar.select(("queue", 1))
    assert window.model.view == [1, 2, 3, 4, 5, 6, 7]
    assert not window.table.isColumnHidden(Column.ORDER)
    window.table.select_id(3)
    window.action("move_up").trigger()
    window.action("move_down").trigger()
    window.table.drop_ids([3], 0)
    assert service.named("move") == [([3], 1, 2), ([3], 1, 5), ([3], 1, 1)]
    window.table.select_id(1)
    window.action("move_up").trigger()  # already the first
    assert len(service.named("move")) == 3
    window.queue_stop.click()
    assert service.named("stop_queue") == [(1,)]
    window.sidebar.select(("group", "all"))
    assert window.table.isColumnHidden(Column.ORDER)


def test_search_and_empty_text(qtbot, window):
    window.action("find").trigger()
    qtbot.keyClicks(window.search, "podcast")
    assert window.model.view == [5]
    window.search.setText("zzz")
    assert window.model.rowCount() == 0
    window.table.grab()


def test_context_menu_moves_and_sorts(window, service):
    window.table.select_id(3)
    menu = window.table_menu()
    subs = {action.text(): action.menu() for action in menu.actions() if action.menu()}
    queues = next(m for text, m in subs.items() if "queue" in text)
    [a for a in queues.actions() if a.text() == "Night"][0].trigger()
    assert service.named("move") == [([3], 2, None)]
    kinds = next(m for text, m in subs.items() if "category" in text)
    [a for a in kinds.actions() if a.text() == "Music"][0].trigger()
    assert service.named("edit")[0][0].category_id == 3


def test_errors_are_readable(qtbot, window, service):
    error = Exception("https://secret.example/?token=1")
    service.answers["pause"] = error
    window.table.select_id(1)
    window.action("pause").trigger()
    qtbot.waitUntil(window.notice.isVisible)
    assert window.notice.text.text() == "Something went wrong"


def test_expired_link_offers_a_new_one(qtbot, window, control, service):
    window.table.select_id(6)
    assert window.details.notice.isVisible()
    window.action("resume").trigger()  # resuming would only fail again
    assert not service.named("resume")
    dialog = window.dialogs["new_link6"]
    dialog.url.setText("nonsense link")
    dialog.ok.click()
    assert dialog.notice.isVisible()
    dialog.url.setText("https://example.com/new")
    dialog.ok.click()
    qtbot.waitUntil(lambda: "new_link6" not in window.dialogs)
    assert service.named("refresh_link") == [(6, "https://example.com/new")]
    text = "The link has expired. Give a new link."
    control.on_event(ev.StatusChanged(1, Status.FAILED, ErrorCode.LINK_EXPIRED, text))
    window.notice.action.click()
    assert "new_link1" in window.dialogs


def test_browser_downloads_are_asked_one_by_one(qtbot, window, control, service):
    info = LinkInfo("https://example.com/files/holiday-photos.zip", "h.zip", MB, True, 1, full("D"))
    control.on_event(ev.ConfirmDownload(3, info))
    control.on_event(ev.ConfirmDownload(5, info))
    first = window._question[1]
    assert isinstance(first, AddDialog) and first.item.id == 3
    assert first.name.text() == "h.zip"
    first.name.setText("mine.zip")
    first.now.click()
    qtbot.waitUntil(lambda: window._question and window._question[0] == 5)
    item, start, _ = service.named("confirm")[0]
    assert (item.id, item.file_name, start) == (3, "mine.zip", True)
    assert not service.named("remove")
    window._question[1].close()  # closing means: no, thank you
    assert service.named("remove") == [(5, False)]
    assert window._question is None


def test_a_question_closes_when_its_download_is_gone(window, control, service):
    info = LinkInfo("https://example.com/x.zip", "x.zip", None, False, None, full("D"))
    control.on_event(ev.ConfirmDownload(3, info))
    control.on_event(ev.DownloadRemoved(3))
    assert window._question is None and not service.named("remove")
    control.on_event(ev.ConfirmDownload(555, info))  # it was removed before the event came
    assert window._question is None


def test_changed_file_question(window, control, service):
    control.on_event(ev.FileChangedOnServer(5))
    window._question[1].buttons["restart"].click()
    assert service.named("restart") == [(5,)]
    control.on_event(ev.FileChangedOnServer(5))
    window._question[1].close()  # deciding later changes nothing
    assert not service.named("remove")
    control.on_event(ev.FileChangedOnServer(5))
    window._question[1].buttons["remove"].click()
    assert service.named("remove") == [(5, False)]


def test_links_from_a_page(qtbot, window, control, service):
    links = tuple((f"https://a.example/{n}.{'zip' if n % 2 else 'pdf'}", "t") for n in range(500))
    context = RequestContext(referrer="https://a.example/")
    control.on_event(ev.ChooseLinks(links, context))
    dialog = window._question[1]
    dialog.links.types.setCurrentIndex(1)
    dialog.links._filter()
    assert len(dialog.links.urls()) == 250
    dialog.links.none.click()
    assert dialog.links.urls() == []
    dialog.links.all.click()
    qtbot.waitUntil(dialog.add.isEnabled)
    dialog.add.click()
    qtbot.waitUntil(lambda: window._question is None)
    urls, queue_id, sent = service.named("add_many")[0]
    assert len(urls) == 250 and all(u.endswith(".pdf") for u in urls)
    assert queue_id == 1 and sent == context
    assert service.named("start_queue") == [(1,)]


def test_countdown(window, control, service):
    control.on_event(ev.FinishCountdown(AfterAction.SHUTDOWN, 60))
    control.on_event(ev.FinishCountdown(AfterAction.SHUTDOWN, 59))
    dialog = window._finish
    assert dialog.number.text() == "59"
    dialog.stop.click()
    assert service.named("cancel_finish") and window._finish is None
    control.on_event(ev.FinishCountdown(AfterAction.SHUTDOWN, None))
    control.on_event(ev.FinishCountdown(AfterAction.EXIT, 1))
    control.on_event(ev.FinishCountdown(AfterAction.EXIT, 0))
    assert window._finish is None and len(service.named("cancel_finish")) == 1


def test_lists_are_read_again(qtbot, window, control, service):
    service.queues.append(Queue("Slow", id=9))
    control.on_event(ev.ListsChanged())
    qtbot.waitUntil(lambda: ("queue", 9) in window.sidebar.items)
    control.on_event(ev.QueueStateChanged(9, True))
    assert 9 in control.running


def test_no_event_is_lost_while_loading(qtbot, control, service):
    control.load()
    control.on_event(ev.StatusChanged(5, Status.QUEUED))
    control.on_event(ev.DownloadAdded(make_download(50)))
    qtbot.waitUntil(lambda: control._early is None)
    assert control.model.get(5).item.status is Status.QUEUED
    assert control.model.get(50)


def test_import_and_export(qtbot, window, service, monkeypatch):
    monkeypatch.setattr(main_module, "pick_open_file", lambda *_: "C:/in.json")
    monkeypatch.setattr(main_module, "pick_save_file", lambda *_: "C:/out.json")
    window.action("import").trigger()
    qtbot.waitUntil(lambda: "2" in window.notice.text.text())
    window.action("export").trigger()
    qtbot.waitUntil(lambda: "3" in window.notice.text.text())
    assert service.named("import_list") == [("C:/in.json",)]
    assert service.named("export_list") == [("C:/out.json",)]


def test_speed_limits(qtbot, window, control, service):
    window.table.select_id(1)
    window.action("limit").trigger()
    dialog = window.dialogs["limit"]
    dialog.box.setValue(500)
    dialog._save()
    assert service.named("set_speed_limit") == [(500 * 1024, 1)]
    window.limit_button.click()
    dialog = window.dialogs["limit_all"]
    dialog.box.setValue(1024)
    dialog._save()
    qtbot.waitUntil(lambda: "1.0 MB/s" in window.limit_button.text())
    assert service.settings.speed_limit == MB


def test_clipboard_offers_only_when_wanted(window, control):
    board = QApplication.clipboard()
    board.setText("https://a.example/one.zip")
    assert not window.notice.isVisible()
    control.settings.watch_clipboard = True
    board.setText("https://a.example/page")
    assert not window.notice.isVisible()
    board.setText("https://a.example/two.zip")
    assert "two.zip" in window.notice.text.text()
    window.notice.action.click()
    assert window.dialogs["add"].url.text() == "https://a.example/two.zip"
    window.notice.hide()
    control.copy("https://a.example/own.zip")  # our own copy is not offered
    assert not window.notice.isVisible()


def test_every_menu_action_opens_something(qtbot, window):
    for name in "add video batch grabber queues categories settings browser about wizard".split():
        window.action(name).trigger()
        assert window.dialogs[name].isVisible()
        window.action(name).trigger()  # a second time brings the same one back
        qtbot.keyClick(window.dialogs[name], Qt.Key.Key_Escape)
        assert name not in window.dialogs
    window.action("shortcuts").trigger()
    window.dialogs["shortcuts"].close()


def test_every_control_has_a_name_and_keyboard_access(qtbot, window):
    """What a screen reader says, and whether Tab reaches it."""
    for name in "add video batch grabber queues categories settings browser about wizard".split():
        window.action(name).trigger()
        window.dialogs[name].setProperty("test", name)
    kinds = (
        QAbstractButton,
        QAbstractItemView,
        QAbstractSpinBox,
        QComboBox,
        QLineEdit,
        QPlainTextEdit,
    )
    checked = 0
    for top in [window, *window.dialogs.values()]:
        for widget in top.findChildren(object):
            if not isinstance(widget, kinds) or widget.objectName().startswith("qt_"):
                continue
            inner = widget.parent()
            if isinstance(inner, QAbstractSpinBox | QComboBox | QLineEdit | QAbstractItemView):
                continue
            if type(widget).__name__ in ("QHeaderView", "QComboBoxListView", "QToolBarExtension"):
                continue
            text = widget.text() if isinstance(widget, QAbstractButton) else ""
            where = f"{top.windowTitle()}: {type(widget).__name__} {widget.objectName()}"
            if widget.isVisible():
                assert widget.accessibleName() or text, where
                assert widget.focusPolicy() & Qt.FocusPolicy.TabFocus, where
                checked += 1
    assert checked > 60


def test_shortcuts_are_unique(window):
    keys = [a.shortcut().toString() for a in window.findChildren(QAction)]
    keys = [key for key in keys if key]
    assert len(keys) == len(set(keys)) and len(keys) > 20


def test_languages_and_themes_change_while_running(qtbot, window, control):
    for language, word in (("hi", "जोड़ें"), ("gu", "ઉમેરો"), ("en", "Add")):
        control.save_settings(replace(control.settings, language=language, theme="dark"))
        qtbot.waitUntil(lambda word=word: word in window.action("add").text())
        assert word in window.toolbar.widgetForAction(window.action("add")).text()
        window.grab()
    from tezload.ui import theme

    assert theme.colors().dark


def test_closing_hides_to_the_tray(window, control):
    window.can_hide = True
    window.close()
    assert not window.isVisible()
    window.show_up()
    control.settings.close_to_tray = False
    left = []
    window.exit_wanted.connect(lambda: left.append(1))
    window.close()  # downloads are running, so it asks
    assert window.isVisible() and not left
    question(window).buttons["yes"].click()
    assert left


def test_windows_can_always_shut_down(window, monkeypatch):
    window.can_hide = True
    monkeypatch.setattr(QApplication, "isSavingSession", lambda self: True, raising=False)
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted()


def test_dragging_over_the_list(qtbot, window):
    from PySide6.QtGui import QDragMoveEvent

    window.sidebar.select(("queue", 1))
    data = window.model.mimeData([window.model.index(0, 0)])
    event = QDragMoveEvent(
        QPoint(20, 60),
        Qt.DropAction.MoveAction,
        data,
        Qt.MouseButton.LeftButton,
        Qt.KeyboardModifier.NoModifier,
        QEvent.Type.DragMove,
    )
    window.table.dragMoveEvent(event)  # no source: it comes from another program
    assert not event.isAccepted()


def test_twenty_active_downloads_never_freeze_the_window(qtbot, window, control):
    """5,000 rows, 20 of them active with 4 events per second each, and a steady timer."""
    items = [
        make_download(n, status=Status.DOWNLOADING if n <= 20 else Status.COMPLETED)
        for n in range(1, 5001)
    ]
    control.model.load(items)
    window.table.select_id(1)
    window.table.sortByColumn(Column.SPEED, Qt.SortOrder.DescendingOrder)
    gaps, last = [], [time.perf_counter()]

    def beat() -> None:
        now = time.perf_counter()
        gaps.append(now - last[0])
        last[0] = now

    beats = QTimer(interval=5, timeout=beat)
    done = [0]

    def feed() -> None:
        done[0] += MB // 4
        parts = tuple(make_segments(50 * MB, 8, done[0] / (50 * MB)))
        for n in range(1, 21):
            speed = MB * (1 + (n * done[0]) % 7)
            control.on_event(ev.ProgressChanged(n, done[0], 50 * MB, speed, 5, 8, parts))

    feeder = QTimer(interval=250, timeout=feed)
    feeder.start()
    beats.start()
    qtbot.wait(2500)
    feeder.stop()
    beats.stop()
    print(f"longest gap {max(gaps[1:]) * 1000:.0f} ms, {len(gaps)} beats")
    assert len(gaps) > 100
    assert max(gaps[1:]) < 0.15


def test_file_speed_and_network_speed_side_by_side(window, control):
    details = window.details
    window.table.select_id(1)
    assert window.network_text.text() == "" and details.values["network"].text() == "–"
    control.on_event(ev.ProgressChanged(1, 5 * MB, 50 * MB, 2 * MB, 20, 8))
    control.on_event(ev.NetworkSpeed(3 * MB))
    control.model.flush()
    assert window.speed_text.text().startswith("TezLoad speed: ")
    assert window.network_text.text() == "Whole network: 3.0 MB/s (25 Mbit/s)"
    names = {name: details.values[name].accessibleName() for name in ("speed", "network")}
    assert names["speed"] == "File speed: 2.0 MB/s"
    assert names["network"] == "Network speed: 3.0 MB/s (25 Mbit/s)"
    window.table.select_id(5)  # another download shows the same network
    assert details.values["network"].accessibleName() == names["network"]
    i18n.set_language("hi")
    window.retranslate()
    assert window.network_text.text().startswith("पूरा नेटवर्क")
