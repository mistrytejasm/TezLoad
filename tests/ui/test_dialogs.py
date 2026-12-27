import os
from concurrent.futures import Future

import pytest

from tests.ui.fake import FOLDER, MB, PLAYLIST, VIDEO, full, make_download
from tezload.core import events as ev
from tezload.core.models import (
    AfterAction,
    Credentials,
    DuplicateInfo,
    ErrorCode,
    LinkInfo,
    MediaFormat,
    MediaInfo,
    OnDuplicate,
    Schedule,
    Status,
)
from tezload.engine.errors import DownloadError
from tezload.ui import batch_dialog, formats, i18n, settings_dialog, system
from tezload.ui.add_dialog import AddDialog
from tezload.ui.batch_dialog import BatchDialog
from tezload.ui.categories_dialog import CategoriesDialog, read_extensions
from tezload.ui.grabber_dialog import GrabberDialog
from tezload.ui.questions import ask_duplicate
from tezload.ui.queues_dialog import QueuesDialog
from tezload.ui.settings_dialog import SettingsDialog, proxy_problem
from tezload.ui.video_dialog import RESULT, START, WAIT, VideoDialog
from tezload.ui.widgets import Question
from tezload.ui.wizard import Wizard

URL = "https://example.com/files/movie.zip"


@pytest.fixture
def opened(qtbot, control):
    """Show a dialog, and remember how it ended."""

    def show(kind, *args):
        dialog = kind(control, *args) if isinstance(kind, type) else kind
        dialog.results = []
        dialog.finished.connect(dialog.results.append)
        dialog.present()
        return dialog

    return show


def child_question(dialog) -> Question:
    return next(q for q in dialog.findChildren(Question) if q.isVisible())


# ---- add ----


def test_add_a_link(qtbot, opened, service):
    dialog = opened(AddDialog, URL)
    results = dialog.results
    qtbot.waitUntil(lambda: "700 MB" in dialog.facts.text())
    assert dialog.name.text() == "movie.zip"
    assert dialog.folder.path() == os.path.join(FOLDER, "Compressed")
    dialog.connections.setValue(4)
    dialog.checksum.setText("SHA256:" + "A" * 64)
    dialog.now.click()
    qtbot.waitUntil(lambda: bool(results))
    item, context, start, duplicate = service.named("add")[0]
    assert (item.url, item.file_name, item.max_connections) == (URL, "movie.zip", 4)
    assert item.checksum == "sha256:" + "a" * 64
    assert start and duplicate is OnDuplicate.RENAME and context.credentials is None


def test_add_later_without_waiting_for_the_server(qtbot, opened, service):
    service.answers["check_link"] = Future()  # the server never answers
    dialog = opened(AddDialog)
    results = dialog.results
    dialog.url.setText("example.com/a%20b.pdf")
    dialog.check()
    assert dialog.name.text() == "a b.pdf" and dialog.folder.path().endswith("Documents")
    dialog.later.click()
    qtbot.waitUntil(lambda: bool(results))
    item, _, start, _ = service.named("add")[0]
    assert item.url == "https://example.com/a%20b.pdf" and not start
    assert service.answers["check_link"].cancelled()


@pytest.mark.parametrize(
    ("field", "text"),
    [("url", "file:///c:/x"), ("folder", "relative"), ("folder", ""), ("checksum", "123")],
)
def test_add_refuses_wrong_input(qtbot, opened, service, field, text):
    dialog = opened(AddDialog, URL)
    qtbot.waitUntil(lambda: dialog._info is not None)
    widget = getattr(dialog, field)
    (widget.set_path if field == "folder" else widget.setText)(text)
    dialog.now.click()
    assert dialog.notice.isVisible() and not service.named("add")


def test_what_the_user_typed_stays(qtbot, opened, service):
    waiting = service.answers["check_link"] = Future()
    dialog = opened(AddDialog, URL)
    dialog.name.setText("mine.zip")
    dialog.name.textEdited.emit("mine.zip")
    dialog.folder.set_path(full("Mine"))
    dialog.folder.edited.emit()
    waiting.set_result(LinkInfo(URL, "server.zip", None, False, 1, full("Other")))
    qtbot.waitUntil(lambda: dialog._info is not None)
    assert dialog.name.text() == "mine.zip" and dialog.folder.path() == full("Mine")
    assert "not known" in dialog.facts.text()


def test_login_needed(qtbot, opened, service):
    service.answers["check_link"] = DownloadError(
        ErrorCode.AUTH, "The site needs a user name and password"
    )
    dialog = opened(AddDialog, URL)
    qtbot.waitUntil(dialog.extra.isVisible)
    dialog.user.setText("me")
    dialog.password.setText("secret")
    dialog.remember.setChecked(True)
    dialog.now.click()
    qtbot.waitUntil(lambda: bool(service.named("add")))
    login = Credentials("me", "secret")
    assert service.named("save_login") == [("https://example.com", login)]
    assert service.named("add")[0][1].credentials == login


@pytest.mark.parametrize("choice", [OnDuplicate.RESUME, OnDuplicate.OVERWRITE, OnDuplicate.RENAME])
def test_duplicates(qtbot, opened, service, choice):
    service.answers["check_duplicate"] = DuplicateInfo(2, True)
    dialog = opened(AddDialog, URL)
    dialog.now.click()
    qtbot.waitUntil(lambda: bool(dialog.findChildren(Question)))
    ask = child_question(dialog)
    assert set(ask.buttons) == {"cancel", "skip", "overwrite", "resume", "rename"}
    ask.buttons[choice.value].click()
    qtbot.waitUntil(lambda: bool(service.named("add")))
    assert service.named("add")[0][3] is choice


def test_duplicate_skip_and_back(qtbot, opened, service):
    service.answers["check_duplicate"] = DuplicateInfo(None, True)
    dialog = opened(AddDialog, URL)
    results = dialog.results
    dialog.now.click()
    qtbot.waitUntil(lambda: bool(dialog.findChildren(Question)))
    ask = child_question(dialog)
    assert "resume" not in ask.buttons
    ask.close()
    assert dialog.now.isEnabled() and not results
    dialog.now.click()
    qtbot.waitUntil(lambda: any(q.isVisible() for q in dialog.findChildren(Question)))
    child_question(dialog).buttons["skip"].click()
    assert results and not service.named("add")


def test_add_error_keeps_the_form(qtbot, opened, service):
    service.answers["add"] = DownloadError(ErrorCode.DISK_FULL, "The disk is full")
    dialog = opened(AddDialog, URL)
    dialog.now.click()
    qtbot.waitUntil(dialog.notice.isVisible)
    assert dialog.notice.text.text() == "The disk is full" and dialog.now.isEnabled()


def test_edit_a_download(qtbot, control, opened, service):
    item = make_download(5, "podcast.mp3", status=Status.PAUSED, total_bytes=MB)
    dialog = opened(AddDialog.for_edit(control, item))
    results = dialog.results
    dialog.name.setText("new.mp3")
    dialog.now.click()
    qtbot.waitUntil(lambda: bool(results))
    assert service.named("edit")[0][0].file_name == "new.mp3" and item.file_name == "podcast.mp3"


# ---- batch ----


def test_batch(qtbot, opened, service, monkeypatch):
    dialog = opened(BatchDialog)
    results = dialog.results
    assert not dialog.add.isEnabled()
    dialog.text.setPlainText("https://a.example/f[01-03].zip\nrubbish")
    dialog.read()
    assert "1" in dialog.message.text()
    model = dialog.links.model
    from PySide6.QtCore import Qt

    assert model.setData(model.index(1, 0), Qt.CheckState.Unchecked, Qt.ItemDataRole.CheckStateRole)
    monkeypatch.setattr(batch_dialog, "pick_open_file", lambda *_: "C:/links.txt")
    monkeypatch.setattr(system, "read_text", lambda path: "https://b.example/x.pdf")
    dialog.import_button.click()
    qtbot.waitUntil(lambda: len(model.links) == 4)
    model.toggle([1])
    qtbot.waitUntil(lambda: dialog.add.isEnabled() and "3" in dialog.add.text())
    dialog.start.setChecked(False)
    dialog.add.click()
    qtbot.waitUntil(lambda: bool(results))
    assert [u[-7:] for u in service.named("add_many")[0][0]] == ["f01.zip", "f03.zip", "e/x.pdf"]
    assert not service.named("start_queue")


def test_reading_text_files(tmp_path):
    path = tmp_path / "links.txt"
    for encoding in ("utf-8", "utf-8-sig", "utf-16"):
        path.write_text("https://a.example/ü.zip", encoding=encoding)
        assert system.read_text(str(path)) == "https://a.example/ü.zip"


# ---- queues and categories ----


def test_queue_schedule(qtbot, opened, service):
    dialog = opened(QueuesDialog, 2)
    results = dialog.results
    dialog.active.setValue(2)
    dialog.scheduled.setChecked(True)
    dialog.has_stop.setChecked(True)
    for day in dialog.days[5:]:
        day.setChecked(False)
    dialog.after.setCurrentIndex(3)
    dialog.run.click()
    assert service.named("start_queue") == [(2,)]
    dialog.save.click()
    qtbot.waitUntil(lambda: bool(results))
    (queue,) = service.named("save_queue")[0]
    assert queue.schedule == Schedule("22:00", "07:00", [0, 1, 2, 3, 4])
    assert queue.max_active == 2 and queue.after_action is AfterAction.SHUTDOWN
    assert len(service.named("save_queue")) == 1  # the main queue did not change


def test_queue_mistakes_and_delete(qtbot, opened, service):
    dialog = opened(QueuesDialog)
    assert not dialog.delete.isEnabled()  # the main queue stays
    dialog.new.click()
    dialog.name.setText("night")
    dialog.save.click()
    assert dialog.notice.isVisible() and not service.named("save_queue")
    dialog.name.setText("Weekend")
    dialog.scheduled.setChecked(True)
    for day in dialog.days:
        day.setChecked(False)
    dialog.save.click()
    assert "day" in dialog.notice.text.text()
    dialog.delete.click()  # it was never saved, so nothing is asked
    assert dialog.list.count() == 2
    dialog.list.setCurrentRow(1)
    dialog.delete.click()
    child_question(dialog).buttons["yes"].click()
    qtbot.waitUntil(lambda: dialog.list.count() == 1)
    assert service.named("delete_queue") == [(2,)]


def test_categories(qtbot, opened, service):
    assert read_extensions("ZIP, .rar *.7z;zip") == ["zip", "rar", "7z"]
    dialog = opened(CategoriesDialog)
    results = dialog.results
    dialog.new.click()
    dialog.name.setText("Books")
    dialog.extensions.setPlainText(".epub, mobi")
    dialog.folder.set_path("..\\up")
    dialog.save.click()
    assert dialog.notice.isVisible()
    dialog.folder.set_path("Books")
    dialog.save.click()
    qtbot.waitUntil(lambda: bool(results))
    (category,) = service.named("save_category")[0]
    assert (category.name, category.extensions, category.folder) == (
        "Books",
        ["epub", "mobi"],
        "Books",
    )


# ---- video ----


def test_formats_are_chosen_honestly():
    best = formats.default_format(VIDEO.formats)
    assert best.id == "137"
    assert formats.audio_choices(VIDEO.formats, best)[0].id == "140"  # fits MP4
    webm = next(f for f in VIDEO.formats if f.id == "248")
    assert formats.audio_choices(VIDEO.formats, webm)[0].id == "251"
    assert formats.audio_choices(VIDEO.formats)[-1].id == "140-1"  # translated sound comes last
    assert formats.codec("av01.0.13M") == "AV1"
    only_audio = [f for f in VIDEO.formats if f.group == "audio"]
    assert formats.default_format(only_audio).id == "251"
    assert formats.default_format([]) is None


def shown_formats(dialog):
    tops = [dialog.tree.topLevelItem(i) for i in range(dialog.tree.topLevelItemCount())]
    lines = [top.child(i) for top in tops for i in range(top.childCount())]
    return {line.data(0, 256).id: line for line in lines}


def test_video_with_sound(qtbot, opened, service):
    dialog = opened(VideoDialog, VIDEO.url)
    results = dialog.results
    qtbot.waitUntil(lambda: dialog.pages.currentIndex() == RESULT)
    lines = shown_formats(dialog)
    assert set(lines) == {f.id for f in VIDEO.formats}  # nothing is added or hidden
    dialog.tree.setCurrentItem(lines["401"])
    assert "no sound of its own" in dialog.hint.text()
    dialog.subtitles.item(1).setCheckState(dialog.subtitles.item(0).checkState().Checked)
    dialog.tags.setChecked(True)
    dialog.now.click()
    qtbot.waitUntil(lambda: bool(results))
    info, options, folder, entries, start, name = service.named("add_media")[0]
    assert info is VIDEO and options.format_ids == ["401", "140"] and not options.audio_only
    assert options.subtitles == ["hi"] and options.tags and not options.automatic_subtitles
    assert folder.endswith("Video") and entries is None and start and name == ""


def test_audio_only(qtbot, opened, service):
    dialog = opened(VideoDialog, VIDEO.url)
    qtbot.waitUntil(lambda: dialog.pages.currentIndex() == RESULT)
    lines = shown_formats(dialog)
    dialog.tree.setCurrentItem(lines["22"])
    assert dialog.options().format_ids == ["22"] and dialog.hint.text() == ""
    dialog.tree.setCurrentItem(lines["251"])
    assert dialog.options().convert_audio is None and dialog.folder.path().endswith("Music")
    dialog.convert.setCurrentIndex(1)
    assert "does not improve" in dialog.hint.text()
    options = dialog.options()
    assert (options.audio_only, options.convert_audio, options.format_ids) == (True, "mp3", ["251"])


def test_playlist(qtbot, opened, service):
    service.answers["probe_media"] = PLAYLIST
    dialog = opened(VideoDialog, PLAYLIST.url)
    results = dialog.results
    qtbot.waitUntil(lambda: dialog.pages.currentIndex() == RESULT)
    assert dialog.options().max_height == 1080
    dialog.entries.model.toggle([1])
    dialog.later.click()
    qtbot.waitUntil(lambda: bool(results))
    _, options, _, entries, start, _ = service.named("add_media")[0]
    assert entries == [0, 2] and not start and options.format_ids == []


def test_video_cancel_and_errors(qtbot, opened, service):
    waiting = service.answers["probe_media"] = Future()
    dialog = opened(VideoDialog, VIDEO.url)
    assert dialog.pages.currentIndex() == WAIT
    dialog.stop.click()
    assert waiting.cancelled() and dialog.pages.currentIndex() == START
    service.answers["probe_media"] = DownloadError(ErrorCode.PROTECTED, "drm")
    dialog.look()
    qtbot.waitUntil(dialog.notice.isVisible)
    assert dialog.notice.text.text() == "This video is protected and can't be downloaded"
    service.answers["probe_media"] = MediaInfo("https://x.example", "Empty")
    dialog.look()
    qtbot.waitUntil(lambda: "No video" in dialog.notice.text.text())
    again = service.answers["probe_media"] = Future()
    dialog.look()
    dialog.close()
    assert again.cancelled()


def test_video_without_any_sound(qtbot, opened, service):
    service.answers["probe_media"] = MediaInfo(
        "https://x.example", "Silent", formats=(MediaFormat("1", "video", "mp4", 480),)
    )
    dialog = opened(VideoDialog, "https://x.example")
    qtbot.waitUntil(lambda: dialog.pages.currentIndex() == RESULT)
    assert dialog.options().format_ids == ["1"] and "no sound" in dialog.hint.text()


# ---- grabber ----


def test_grabber(qtbot, opened, control, service):
    dialog = opened(GrabberDialog, "a.example/start")
    results = dialog.results
    dialog.types.setText("pdf")
    waiting = service.answers["start_grab"] = Future()
    dialog.go.click()
    control.on_event(ev.GrabFound(5, "https://a.example/1.pdf", "1.pdf", MB))
    control.on_event(ev.GrabFound(4, "https://b.example/other.pdf", "other.pdf", MB))
    waiting.set_result(5)
    qtbot.waitUntil(lambda: dialog.job_id == 5)
    control.on_event(ev.GrabProgress(5, 3, 2, 1))
    assert "3" in dialog.progress.text()
    control.on_event(ev.GrabFound(5, "https://a.example/2.pdf", "2.pdf", None))
    dialog.stop.click()
    assert service.named("stop_grab") == [(5,)]
    control.on_event(ev.GrabFinished(5, stopped=True))
    assert not dialog.running and dialog.go.isEnabled()
    qtbot.waitUntil(dialog.add.isEnabled)
    dialog.add.click()
    qtbot.waitUntil(lambda: bool(results))
    assert service.named("add_many")[0][0] == ["https://a.example/1.pdf", "https://a.example/2.pdf"]
    options = service.named("start_grab")[0][0]
    assert options.url == "https://a.example/start" and options.extensions == ["pdf"]


def test_closing_the_grabber_stops_it(qtbot, opened, service):
    waiting = service.answers["start_grab"] = Future()
    dialog = opened(GrabberDialog, "https://a.example")
    dialog.go.click()
    dialog.close()
    waiting.set_result(8)
    assert service.named("stop_grab") == [(8,)]


# ---- settings and wizard ----


def test_settings_are_saved(qtbot, opened, control, service):
    dialog = opened(SettingsDialog)
    results = dialog.results
    dialog.start_with_windows.setChecked(True)
    dialog.watch_clipboard.setChecked(True)
    dialog.scan.setChecked(True)
    dialog.capture.setChecked(False)
    dialog.connections.setValue(16)
    dialog.limit.setValue(2048)
    dialog.proxy_kind.setCurrentIndex(1)
    dialog.proxy.setText("nonsense")
    dialog.save.click()
    assert dialog.notice.isVisible() and not service.named("save_settings")
    dialog.proxy.setText("socks5://127.0.0.1:1080")
    dialog.proxy_user.setText("me")
    dialog.save.click()
    qtbot.waitUntil(lambda: bool(results))
    new = control.settings
    assert new.start_with_windows and new.watch_clipboard and new.scan_after_download
    assert not new.capture_enabled and new.max_connections == 16
    assert new.speed_limit == 2 * MB and new.proxy == "socks5://127.0.0.1:1080"
    assert new.wizard_done
    assert service.named("save_login") == [("socks5://127.0.0.1:1080", Credentials("me", ""))]


def test_proxy_addresses():
    for good in ("http://a.example:80", "https://a.example", "socks5h://[::1]:9"):
        assert proxy_problem(good) == ""
    for bad in ("a.example:80", "ftp://a.example", "http://", "http://a:99999", "http://u:p@a"):
        assert proxy_problem(bad)


def test_saved_logins(qtbot, opened, service):
    dialog = opened(SettingsDialog, "logins")
    dialog.login_save.click()
    assert not service.named("save_login")
    dialog.site.setText("a.example/some/page?x=1")
    dialog.site_user.setText("me")
    dialog.site_password.setText("pw")
    dialog.login_save.click()
    qtbot.waitUntil(lambda: "saved" in dialog.login_message.text())
    assert dialog.site_password.text() == ""
    dialog.login_delete.click()
    child_question(dialog).buttons["yes"].click()
    qtbot.waitUntil(lambda: len(service.named("save_login")) == 2)
    assert service.named("save_login") == [
        ("https://a.example", Credentials("me", "pw")),
        ("https://a.example", None),
    ]


def test_video_tools(qtbot, opened, control, service):
    dialog = opened(SettingsDialog, "tools")
    qtbot.waitUntil(lambda: len(dialog.tool_rows) == 3)
    rows = dialog.tool_rows
    assert rows["yt-dlp"]["update"].isEnabled() and not rows["deno"]["update"].isEnabled()
    dialog.tool_check.click()
    assert service.named("tool_status") == [(False,), (True,)]
    waiting = service.answers["update_tool"] = Future()
    qtbot.waitUntil(dialog.tool_check.isEnabled)
    rows["yt-dlp"]["update"].click()
    control.on_event(ev.ToolProgress("yt-dlp", MB, 4 * MB))
    assert rows["yt-dlp"]["bar"].value() == 250 and not rows["yt-dlp"]["update"].isEnabled()
    waiting.set_exception(DownloadError(ErrorCode.TOOL, "The tool folder could not be changed"))
    qtbot.waitUntil(lambda: "folder" in dialog.tool_message.text())
    assert rows["yt-dlp"]["update"].isEnabled()
    rows["yt-dlp"]["back"].click()
    qtbot.waitUntil(lambda: bool(service.named("roll_back_tool")))


def test_browser_setup_is_live(qtbot, opened, control, service):
    dialog = opened(SettingsDialog, "browser")
    setup = dialog.setup
    assert "Not connected" in setup.state.text()
    control.on_event(ev.BrowserConnected("brave", "1.0"))
    assert setup.state.text() == "Connected: Brave"
    setup.browser.setCurrentIndex(1)
    assert setup.address.text() == "brave://extensions"
    setup.repair.click()
    qtbot.waitUntil(lambda: "Chrome, Brave" in setup.message.text())


def test_wizard(qtbot, opened, control, service):
    dialog = opened(Wizard)
    results = dialog.results
    dialog.language.setCurrentIndex(2)
    dialog.language.activated.emit(2)
    assert dialog.next.text() == "આગળ"
    dialog.next.click()
    dialog.folder.set_path("nowhere")
    dialog.next.click()
    assert dialog.pages.currentIndex() == 1 and dialog.notice.isVisible()
    dialog.folder.set_path(full("Get"))
    dialog.next.click()
    assert "chrome://extensions" in dialog.setup.address.text()
    dialog.next.click()
    dialog.next.click()
    qtbot.waitUntil(lambda: bool(results))
    assert service.settings.wizard_done and service.settings.download_dir == full("Get")
    assert service.settings.language == "gu"


def test_closing_the_wizard_changes_nothing(opened, service):
    from tezload.ui import theme

    dialog = opened(Wizard)
    dialog.theme.setCurrentIndex(2)
    dialog.theme.activated.emit(2)
    dialog.language.setCurrentIndex(1)
    dialog.language.activated.emit(1)
    assert theme.colors().dark and i18n.language() == "hi"
    dialog.close()
    assert i18n.language() == "en" and not service.named("save_settings")
    assert settings_dialog.THEMES[0] == "system"


@pytest.mark.parametrize("language", ["en", "hi", "gu"])
def test_question_buttons_are_never_cut_off(qtbot, window, language):
    i18n.set_language(language)
    ask = ask_duplicate(window, "movie.zip", DuplicateInfo(1, True), lambda _: None)
    qtbot.wait(30)
    buttons = list(ask.buttons.values())
    for item in buttons:
        assert item.width() >= item.sizeHint().width()
    for left, right in zip(buttons, buttons[1:], strict=False):
        assert left.geometry().right() < right.geometry().left()
    ask.close()
