"""The whole engine through its service thread, as the UI uses it. Features B1 to B8, E8."""

import json
import sqlite3
import threading
import time
from pathlib import Path

import pytest

from tezload.core import events as ev
from tezload.core import scan
from tezload.core.instance import AlreadyRunning
from tezload.core.models import (
    MAIN_QUEUE,
    AfterAction,
    Category,
    Credentials,
    Download,
    ErrorCode,
    MediaFormat,
    MediaInfo,
    OnDuplicate,
    Queue,
    RequestContext,
    Status,
)
from tezload.core.network import NetworkMeter
from tezload.core.scheduler import Scheduler
from tezload.core.service import EngineService
from tezload.engine import files
from tezload.engine.errors import DownloadError

MB = 1024 * 1024


class App:
    def __init__(self, folder: Path):
        self.events, self.power = [], []
        self.folder = folder
        self.open()
        settings = self.call("snapshot").settings
        settings.download_dir = str(folder)
        settings.confirm_browser_downloads = False
        self.call("save_settings", settings)

    def open(self):
        self.service = EngineService(
            self.events.append, run_power=self.power.append, find_login=lambda site: None
        )
        self.service.start()
        self.engine = self.service._engine

    def call(self, name, *args, **kwargs):
        return self.service.call(name, *args, **kwargs).result(20)

    def ask(self, kind, **fields):
        msg = {"v": 1, "type": kind, "id": "x", **fields}
        return self.service.browser_request(msg).result(20)

    def item(self, item_id) -> Download:
        return next(i for i in self.call("snapshot").downloads if i.id == item_id)

    def until(self, test, timeout=15):
        end = time.monotonic() + timeout
        while not (found := test()):
            assert time.monotonic() < end, "waited too long"
            time.sleep(0.01)
        return found

    def of(self, kind):
        return [e for e in list(self.events) if isinstance(e, kind)]

    def statuses(self):
        return [i.status for i in self.call("snapshot").downloads]

    def new(self, url, name="", **fields):
        return Download(url, name, str(self.folder), **fields)


@pytest.fixture
def app(tmp_path):
    result = App(tmp_path / "files")
    yield result
    result.service.stop()


def test_one_engine_only_and_clean_stop(app, server):
    with pytest.raises(AlreadyRunning):
        EngineService(print).start()
    res = server.add("/a.bin", size=2 * MB, rate=300_000)
    item_id = app.call("add", app.new(server.url("/a.bin")))
    app.until(lambda: app.of(ev.ProgressChanged) and app.events[-1])
    app.service.stop()
    app.service.stop()
    assert app.service.call("snapshot").exception(5)
    res.rate = None
    app.open()
    assert app.item(item_id).status is Status.PAUSED
    app.call("resume", item_id)
    app.until(lambda: app.item(item_id).status is Status.COMPLETED)
    assert (app.folder / "a.bin").read_bytes() == res.data
    with pytest.raises(ValueError):
        app.service.call("close")


def test_cookie_files_of_a_crash_are_deleted_at_start(app):
    app.service.stop()
    left = Path(app_home()) / "media-temp" / "abc" / "cookies.txt"
    left.parent.mkdir(parents=True)
    left.write_text("secret")
    from tezload.media import process

    process._cleaned.clear()
    app.open()
    app.until(lambda: not left.parent.exists())


def test_events_carry_copies(app, server):
    server.add("/a.bin", size=10)
    app.call("add", app.new(server.url("/a.bin")))
    added = app.of(ev.DownloadAdded)[0].download
    app.until(lambda: app.statuses() == [Status.COMPLETED])
    assert added.status is Status.QUEUED


# ---- B1 ----


def test_b1_files_go_to_their_folders(app, server):
    names = {"a.zip": "Compressed", "b.pdf": "Documents", "c.mp3": "Music", "d.mp4": "Video"}
    names |= {"e.exe": "Programs", "f.xyz": ""}
    for name in names:
        server.add("/" + name, size=10)
    app.call("add_many", [server.url("/" + n) for n in names], MAIN_QUEUE)
    app.call("start_queue", MAIN_QUEUE)
    app.until(lambda: set(app.statuses()) == {Status.COMPLETED})
    for name, folder in names.items():
        assert (app.folder / folder / name).stat().st_size == 10


def test_b1_own_categories(app, server):
    server.add("/a.xyz", size=10)
    new = app.call("save_category", Category("Mine", [".XYZ"], ""))
    info = app.call("check_link", server.url("/a.xyz"))
    assert info.category_id == new and Path(info.save_dir) == app.folder / "Mine"
    assert info.size == 10 and info.resumable
    for bad in (Category("mine", [], ""), Category(" ", [], "")):
        with pytest.raises(DownloadError):
            app.call("save_category", bad)
    item_id = app.call("add", app.new(info.url, category_id=new), None, False)
    app.call("delete_category", new)
    assert app.item(item_id).category_id is None


# ---- B2, B4 ----


def test_b2_limit_and_order(app, server):
    for n in range(6):
        server.add(f"/{n}", size=60_000, rate=300_000)
    queue = app.call("save_queue", Queue("Two", max_active=2))
    app.call("add_many", [server.url(f"/{n}") for n in range(6)], queue)
    ids = [i.id for i in app.call("snapshot").downloads]
    app.call("move", [ids[5]], queue, ids[0])
    app.call("start_queue", queue)
    most = 0
    while queue in app.call("snapshot").running_queues:
        most = max(most, sum(map(app.engine.manager.is_running, ids)))
        time.sleep(0.005)
    assert most == 2
    assert set(app.statuses()) == {Status.COMPLETED}
    started = [e.download_id for e in app.of(ev.StatusChanged) if e.status is Status.PROBING]
    assert started == [ids[5], *ids[:5]]


def test_b2_stop_and_continue_a_queue(app, server):
    for n in range(3):
        server.add(f"/{n}", size=MB, rate=300_000)
    app.call("add_many", [server.url(f"/{n}") for n in range(3)], MAIN_QUEUE)
    app.call("start_queue", MAIN_QUEUE)
    app.until(lambda: app.statuses().count(Status.DOWNLOADING) == 3)
    app.call("stop_queue", MAIN_QUEUE)
    assert set(app.statuses()) == {Status.QUEUED}
    for n in range(3):
        server.resources[f"/{n}"].rate = None
    app.call("resume_all")
    app.until(lambda: set(app.statuses()) == {Status.COMPLETED})


def test_b2_delete_queue_keeps_its_downloads(app, server):
    queue = app.call("save_queue", Queue("Temp"))
    item_id = app.call("add", app.new("http://e.com/a", queue_id=queue), None, False)
    app.call("delete_queue", queue)
    assert app.item(item_id).queue_id == MAIN_QUEUE
    with pytest.raises(DownloadError):
        app.call("delete_queue", MAIN_QUEUE)


@pytest.mark.parametrize("cancel", [False, True])
def test_b4_when_finished(app, server, cancel):
    app.engine.tick = 0.005
    server.add("/a", size=10)
    main = app.call("snapshot").queues[0]
    main.after_action = AfterAction.SHUTDOWN
    app.call("save_queue", main)
    app.call("add_many", [server.url("/a")], MAIN_QUEUE)
    app.call("start_queue", MAIN_QUEUE)
    app.until(lambda: app.of(ev.FinishCountdown))
    if cancel:
        app.call("cancel_finish")
        app.until(lambda: app.of(ev.FinishCountdown)[-1].seconds is None)
        time.sleep(0.5)
        assert app.power == []
    else:
        app.until(lambda: app.power)
        assert app.power == [AfterAction.SHUTDOWN]
        steps = [e.seconds for e in app.of(ev.FinishCountdown)]
        assert steps == list(range(60, -1, -1))


def test_b4_waits_for_other_downloads(app, server):
    app.engine.tick = 0.001
    server.add("/a", size=10)
    slow = server.add("/slow", size=MB, rate=200_000)
    other = app.call("add", app.new(server.url("/slow")))
    main = app.call("snapshot").queues[0]
    main.after_action = AfterAction.EXIT
    app.call("save_queue", main)
    app.until(lambda: app.item(other).status is Status.DOWNLOADING)
    second = app.call("save_queue", Queue("Q", after_action=AfterAction.EXIT))
    app.call("add_many", [server.url("/a")], second)
    app.call("start_queue", second)
    app.until(lambda: app.statuses().count(Status.COMPLETED) == 1)
    time.sleep(0.3)
    assert not app.of(ev.FinishCountdown)
    slow.rate = None
    app.call("restart", other)
    app.until(lambda: app.of(ev.ExitRequested))


# ---- B5, B6 ----


def test_b5_many_links(app, server):
    urls = [f"http://e.com/f{n}.zip" for n in range(1000)]
    assert app.call("add_many", urls + urls[:5], MAIN_QUEUE) == 1000
    with pytest.raises(DownloadError):
        app.call("add_many", ["file:///C:/x"], MAIN_QUEUE)


def test_b6_duplicates(app, server):
    res = server.add("/a.bin", size=1000)
    url = server.url("/a.bin")
    first = app.call("add", app.new(url, "a.bin"))
    app.until(lambda: app.statuses() == [Status.COMPLETED])
    found = app.call("check_duplicate", url, str(app.folder), "a.bin")
    assert (found.download_id, found.file_exists) == (first, True)
    assert not app.call("check_duplicate", server.url("/b"), str(app.folder), "b.bin")

    assert app.call("add", app.new(url, "a.bin"), None, True, OnDuplicate.SKIP) is None
    # A finished download cannot be continued, so the link is downloaded again.
    assert app.call("add", app.new(url, "a.bin"), None, True, OnDuplicate.RESUME) != first
    app.until(lambda: app.statuses() == [Status.COMPLETED] * 2)
    assert (app.folder / "a (1).bin").read_bytes() == res.data

    (app.folder / "a.bin").write_text("old")
    res.rate = 2000
    app.call("add", app.new(url, "a.bin"), None, True, OnDuplicate.OVERWRITE)
    app.until(lambda: Status.DOWNLOADING in app.statuses())
    assert (app.folder / "a.bin").read_text() == "old"  # replaced only when complete
    app.until(lambda: app.statuses() == [Status.COMPLETED] * 3)
    assert (app.folder / "a.bin").read_bytes() == res.data
    assert len(list(app.folder.iterdir())) == 2


# ---- B8 ----


def test_b8_export_and_import(app, server, tmp_path):
    server.add("/a.zip", size=10)
    context = RequestContext(
        cookies=[{"name": "s", "value": "COOKIE", "domain": "e.com", "path": "/"}],
        credentials=Credentials("raj", "PASSWORD"),
    )
    app.call("add", app.new(server.url("/a.zip")), context)
    app.until(lambda: app.statuses() == [Status.COMPLETED])
    url = "http://raj:PASSWORD@e.com/ગુજરાતી.pdf".replace("ગુજરાતી", "%E0%AA%97")
    app.call("add", app.new(url, "b.pdf"), context, False)
    path = tmp_path / "list.json"
    assert app.call("export_list", str(path)) == 2
    text = path.read_text("utf-8")
    assert "PASSWORD" not in text and "COOKIE" not in text
    before = app.call("snapshot").downloads
    assert app.call("import_list", str(path)) == 0
    for item in before:
        app.call("remove", item.id)
    assert app.call("import_list", str(path)) == 2
    after = app.call("snapshot").downloads
    for old, new in zip(before, after, strict=True):
        for name in ("url", "file_name", "save_dir", "status", "total_bytes", "category_id"):
            assert getattr(old, name) == getattr(new, name)
    for bad in ("[]", "{}", "x", '{"version":1,"downloads":[{"url":"file:///x"}]}'):
        path.write_text(bad)
        with pytest.raises(DownloadError):
            app.call("import_list", str(path))
    data = {"version": 1, "downloads": [{"url": "http://e.com/z", "file_name": "..\\..\\x.exe"}]}
    path.write_text(json.dumps(data))
    app.call("import_list", str(path))
    item = app.call("snapshot").downloads[-1]
    assert (item.file_name, item.save_dir) == ("x.exe", str(app.folder))


# ---- editing and settings ----


def test_edit_moves_the_unfinished_file(app, server, tmp_path):
    res = server.add("/a.bin", size=MB, rate=400_000)
    item_id = app.call("add", app.new(server.url("/a.bin")))
    app.until(lambda: app.item(item_id).done_bytes > 0)
    app.call("pause", item_id)
    item = app.item(item_id)
    item.save_dir, item.file_name = str(tmp_path / "other"), "new.bin"
    app.call("edit", item)
    assert not list(app.folder.glob("*.tezpart"))
    res.rate = None
    server.hits.clear()
    app.call("resume", item_id)
    app.until(lambda: app.item(item_id).status is Status.COMPLETED)
    assert (tmp_path / "other" / "new.bin").read_bytes() == res.data
    assert not any(h.headers["range"].startswith("bytes=0-1") for h in server.hits)


def test_settings_are_checked_and_kept(app, monkeypatch):
    saved = {}
    monkeypatch.setattr("tezload.storage.logins.save_login", lambda o, c: saved.update({o: c}))
    settings = app.call("snapshot").settings
    settings.proxy, settings.theme = "http://raj:PASSWORD@127.0.0.1:8080", "dark"
    settings.speed_limit = 50_000
    app.call("save_settings", settings)
    assert saved["http://127.0.0.1:8080"].password == "PASSWORD"
    app.service.stop()
    raw = b"".join(p.read_bytes() for p in Path(app_home()).glob("tezload.db*"))
    assert b"PASSWORD" not in raw
    app.open()
    settings = app.call("snapshot").settings
    assert (settings.proxy, settings.theme) == ("http://127.0.0.1:8080", "dark")
    assert app.engine.manager.limit.rate == 50_000
    for name, value in (("max_connections", 0), ("proxy", "nonsense"), ("speed_limit", 5)):
        bad = app.call("snapshot").settings
        setattr(bad, name, value)
        with pytest.raises(DownloadError):
            app.call("save_settings", bad)


def app_home():
    from tezload.config import data_dir

    return data_dir()


def test_old_database_is_upgraded(tmp_path):
    from tezload.storage import db

    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.executescript(db.MIGRATIONS[0] + "PRAGMA user_version = 1;")
    old.execute(
        "INSERT INTO downloads (kind, url, file_name, save_dir, status, created_at) "
        "VALUES ('http', 'http://e.com', 'a', 'C:/', 'paused', '')"
    )
    old.commit()
    old.close()
    new = db.open_database(path)
    assert tuple(new.execute("SELECT queue_id, overwrite FROM downloads").fetchone()) == (1, 0)
    new.close()


# ---- browser ----


def test_browser_download_is_confirmed_first(app, server):
    settings = app.call("snapshot").settings
    settings.confirm_browser_downloads = True
    app.call("save_settings", settings)
    res = server.add("/a.zip", size=100, cookie="s=1")
    app.call("start_queue", MAIN_QUEUE)
    cookies = [{"name": "s", "value": "1", "domain": "127.0.0.1", "path": "/"}]
    fields = {"url": server.url("/a.zip"), "fileName": "C:\\x\\a.zip", "cookies": cookies}
    assert app.ask("add_download", **fields)["data"] == {"accepted": True}
    event = app.until(lambda: app.of(ev.ConfirmDownload))[0]
    assert event.info.size == 100 and event.info.file_name == "a.zip"
    app.call("start_queue", MAIN_QUEUE)
    time.sleep(0.1)
    item = app.item(event.download_id)
    assert item.status is Status.QUEUED  # a running queue must not start it early
    item.file_name = "mine.zip"
    app.call("confirm", item, True, OnDuplicate.RENAME)
    app.until(lambda: app.item(item.id).status is Status.COMPLETED)
    assert (app.folder / "Compressed" / "mine.zip").read_bytes() == res.data


def test_the_app_hears_about_a_browser_download_without_a_question(app, server):
    server.add("/a.zip", size=100)
    assert app.ask("add_download", url=server.url("/a.zip"), fileName="a.zip")["ok"]
    started = app.until(lambda: app.of(ev.BrowserDownloadStarted))[0]
    app.until(lambda: app.item(started.download_id).status is Status.COMPLETED)
    assert not app.of(ev.ConfirmDownload)


def test_a_video_from_the_browser_is_confirmed_too(app, monkeypatch):
    settings = app.call("snapshot").settings
    settings.confirm_browser_downloads = True
    app.call("save_settings", settings)
    picture = MediaFormat("299", "video", "mp4", height=1080, fps=60, size=1000)
    formats = (picture, MediaFormat("140", "audio", "m4a", size=200), MediaFormat("9", "audio", ""))

    async def fake(url, context=None, longest=5000):
        return MediaInfo(url, "A film", formats=formats)

    monkeypatch.setattr(app.engine, "probe_media", fake)
    key = app.ask("probe_media", url="http://127.0.0.1:9/v")["data"]["probeId"]
    app.until(lambda: app.ask("media_formats", probeId=key, page=0)["data"]["state"] == "ready")
    reply = app.ask("add_media", probeId=key, formatIds=["299", "140"])
    assert reply["data"] == {"accepted": True, "asking": True}
    event = app.until(lambda: app.of(ev.ConfirmDownload))[0]
    assert (event.info.size, event.info.formats) == (1200, formats[:2])
    app.call("start_queue", MAIN_QUEUE)
    time.sleep(0.1)
    item = app.item(event.download_id)
    assert (item.status, item.file_name) == (Status.QUEUED, "A film")  # nothing starts early
    started = []
    monkeypatch.setattr(app.engine.manager, "_start", lambda item: started.append(item.id))
    app.call("confirm", item, True, OnDuplicate.RENAME)
    assert started == [item.id]
    app.ask("add_media", probeId=key, formatIds=["299", "9"])
    assert app.until(lambda: app.of(ev.ConfirmDownload)[1:])[0].info.size is None


@pytest.mark.parametrize(
    ("found", "shown"), [("master", "My film"), ("Video", "My film"), ("Real name", "Real name")]
)
def test_a_stream_gets_the_title_of_its_page(app, monkeypatch, found, shown):
    async def fake(url, context=None, longest=5000):
        return MediaInfo(url, found, formats=(MediaFormat("1", "both", "mp4"),))

    monkeypatch.setattr(app.engine, "probe_media", fake)
    fields = {"url": "http://e.com/v/master.m3u8?x=1", "title": "My film"}
    key = app.ask("probe_media", **fields)["data"]["probeId"]
    reply = app.until(
        lambda: (
            (r := app.ask("media_formats", probeId=key, page=0)["data"])["state"] == "ready" and r
        )
    )
    assert reply["title"] == shown


def test_a_slow_server_tells_the_size_later(app, monkeypatch):
    settings = app.call("snapshot").settings
    settings.confirm_browser_downloads = True
    app.call("save_settings", settings)
    monkeypatch.setattr("tezload.core.browser.CHECK_TIME", 0.05)
    go = threading.Event()

    async def slow(url, context=None):
        import asyncio

        await asyncio.to_thread(go.wait, 10)
        return app.engine.describe(url, "server.zip", 100, False)

    monkeypatch.setattr(app.engine, "check_link", slow)
    app.ask("add_download", url="http://127.0.0.1:9/a.zip", fileName="a.zip")
    asked = app.until(lambda: app.of(ev.ConfirmDownload))[0]
    assert asked.checking and asked.info.size is None
    go.set()
    late = app.until(lambda: app.of(ev.LinkChecked))[0]
    assert late.download_id == asked.download_id
    assert (late.info.size, late.info.resumable, late.info.file_name) == (100, False, "a.zip")


def test_browser_messages(app, server, monkeypatch):
    reply = app.ask("hello", extVersion="1.0", browser="Chrome")
    assert reply["ok"] and app.call("browser_state") == {"Chrome": "1.0"}
    assert app.ask("get_settings")["data"] == {"captureEnabled": True}
    assert app.ask("status")["data"] == {"active": 0, "queued": 0, "speed": 0}
    assert app.ask("add_links", links=[{"url": "http://e.com/a", "text": "A"}] * 2)["data"] == {
        "count": 1
    }
    assert app.of(ev.ChooseLinks)[0].links == (("http://e.com/a", "A"),)
    assert app.ask("nope")["error"]["code"] == "unsupported_type"
    assert app.ask("add_download", url="file:///x")["error"]["code"] == "unsupported_url"

    go = threading.Event()
    formats = tuple(MediaFormat(str(n), "video", "mp4", height=n) for n in range(250))

    async def fake(url, context=None, longest=5000):
        import asyncio

        await asyncio.to_thread(go.wait)
        if "drm" in url:
            raise DownloadError(ErrorCode.PROTECTED, "This video is protected")
        return MediaInfo(url, "Title", formats=formats)

    monkeypatch.setattr(app.engine, "probe_media", fake)
    key = app.ask("probe_media", url="http://e.com/v")["data"]["probeId"]
    assert app.ask("media_formats", probeId=key, page=0)["data"]["state"] == "working"
    go.set()
    first = app.until(
        lambda: (
            (r := app.ask("media_formats", probeId=key, page=0)["data"])["state"] == "ready" and r
        )
    )
    assert (first["pages"], len(first["formats"])) == (3, 100)
    assert len(app.ask("media_formats", probeId=key, page=2)["data"]["formats"]) == 50
    assert app.ask("add_media", probeId=key, formatIds=["999"])["error"]["code"] == "bad_request"
    assert app.ask("media_formats", probeId="old", page=0)["error"]["code"] == "not_found"
    go.clear()
    key = app.ask("probe_media", url="http://e.com/v")["data"]["probeId"]
    task = app.engine.browser._probes[key].task
    assert app.ask("cancel_probe", probeId=key)["ok"]
    app.until(task.cancelled)
    go.set()
    key = app.ask("probe_media", url="http://e.com/drm")["data"]["probeId"]
    failed = app.until(
        lambda: (
            (r := app.ask("media_formats", probeId=key, page=0)["data"])["state"] == "failed" and r
        )
    )
    assert failed["code"] == "protected"


def test_c9_private_downloads_are_never_saved(app, server, tmp_path):
    res = server.add("/secret-name.zip", size=1000)
    server.add("/secret-slow.bin", size=MB, rate=100_000)
    for name in ("secret-name.zip", "secret-slow.bin"):
        fields = {"url": server.url("/" + name), "fileName": name, "private": True}
        assert app.ask("add_download", **fields)["ok"]
    app.until(lambda: app.statuses() == [Status.COMPLETED, Status.DOWNLOADING])
    app.until(lambda: any(e.done_bytes > 50_000 for e in app.of(ev.ProgressChanged)))
    assert (app.folder / "Compressed" / "secret-name.zip").read_bytes() == res.data
    slow = app.call("snapshot").downloads[1].id
    app.call("pause", slow)
    app.call("resume", slow)
    app.call("add", app.new("http://e.com/normal"), None, False)
    path = tmp_path / "list.json"
    assert app.call("export_list", str(path)) == 1
    assert "secret" not in path.read_text()
    app.service.stop()
    raw = b"".join(p.read_bytes() for p in Path(app_home()).rglob("*") if p.is_file())
    assert b"secret" not in raw and b"normal" in raw
    assert not list(app.folder.rglob("*.tezpart"))
    app.open()
    assert [i.url for i in app.call("snapshot").downloads] == ["http://e.com/normal"]


def test_links_chosen_in_the_browser_start_directly(app, server):
    server.add("/a.zip", size=10, cookie="s=1")
    cookies = [{"name": "s", "value": "1", "domain": "127.0.0.1", "path": "/"}]
    links = [{"url": server.url("/a.zip"), "text": "A"}]
    assert app.ask("add_links", links=links, cookies=cookies, chosen=True)["data"]["count"] == 1
    app.until(lambda: app.statuses() == [Status.COMPLETED])
    assert not app.of(ev.ChooseLinks)


def test_a_late_answer_never_downloads_twice(app, server):
    old = int(time.time() * 1000) - 4000
    reply = app.ask("add_download", url=server.url("/a"), sentAt=old)
    assert reply["error"]["code"] == "timeout" and app.statuses() == []


# ---- found in the review ----


def test_nothing_starts_while_an_unfinished_file_is_copied(app, server, tmp_path, monkeypatch):
    res = server.add("/a.bin", size=2 * MB, rate=300_000)
    item_id = app.call("add", app.new(server.url("/a.bin"), "a.bin"))
    app.until(lambda: any(e.done_bytes > 100_000 for e in app.of(ev.ProgressChanged)))
    app.call("pause", item_id)
    res.rate = None
    copying, go, real = threading.Event(), threading.Event(), files.copy_safely

    def slow(old, new):
        copying.set()
        go.wait(10)
        real(old, new)

    monkeypatch.setattr(files, "copy_safely", slow)
    item = app.item(item_id)
    item.save_dir = str(tmp_path / "other")
    moving = app.service.call("edit", item)
    assert copying.wait(10)
    resuming = app.service.call("resume", item_id)
    app.call("resume_all")
    time.sleep(0.3)
    assert app.item(item_id).status is not Status.DOWNLOADING
    go.set()
    moving.result(20)
    resuming.result(20)
    app.until(lambda: app.item(item_id).status is Status.COMPLETED)
    assert (tmp_path / "other" / "a.bin").read_bytes() == res.data
    assert not list(app.folder.rglob("*.tezpart"))


def test_cookies_with_any_letters(app, server):
    on_the_wire = "s=caf\u00e9".encode().decode("latin-1")
    res = server.add("/a.bin", size=1000, cookie=on_the_wire)
    cookies = [{"name": "s", "value": "caf\u00e9", "domain": "127.0.0.1", "path": "/"}]
    assert app.ask("add_download", url=server.url("/a.bin"), cookies=cookies)["ok"]
    app.until(lambda: app.statuses() == [Status.COMPLETED])
    assert next(app.folder.rglob("a.bin")).read_bytes() == res.data


def test_an_imported_list_cannot_choose_the_folder(app, tmp_path):
    ok = str(app.folder / "Videos" / "x")
    folders = [str(tmp_path / "Startup"), "\\\\server\\share", str(app.folder / ".." / "up"), ok]
    rows = [{"url": f"http://e.com/{n}.zip", "save_dir": f} for n, f in enumerate(folders)]
    rows.append({**rows[1], "url": "http://e.com/old.zip", "completed": True})
    path = tmp_path / "list.json"
    path.write_text(json.dumps({"version": 1, "downloads": rows}))
    assert app.call("import_list", str(path)) == 5
    found = [i.save_dir for i in app.call("snapshot").downloads]
    assert found == [str(app.folder)] * 3 + [ok, str(app.folder)]


def test_a_new_download_stops_the_countdown(app, server):
    app.engine.tick = 0.02
    server.add("/a", size=10)
    slow = server.add("/slow", size=MB, rate=100_000)
    main = app.call("snapshot").queues[0]
    main.after_action = AfterAction.SLEEP
    app.call("save_queue", main)
    app.call("add_many", [server.url("/a")], MAIN_QUEUE)
    app.call("start_queue", MAIN_QUEUE)
    app.until(lambda: app.of(ev.FinishCountdown))
    late = app.call("add", app.new(server.url("/slow")))
    app.until(lambda: app.of(ev.FinishCountdown)[-1].seconds is None)
    time.sleep(1.5)
    assert app.power == [] and app.item(late).status is Status.DOWNLOADING
    app.call("pause", late)
    slow.rate = None
    app.call("resume", late)
    app.until(lambda: app.power == [AfterAction.SLEEP])


def test_continuing_a_finished_download_keeps_the_new_one(app, server):
    settings = app.call("snapshot").settings
    settings.confirm_browser_downloads = True
    app.call("save_settings", settings)
    res = server.add("/a.zip", size=1000)
    first = app.call("add", app.new(server.url("/a.zip"), "a.zip"))
    app.until(lambda: app.statuses() == [Status.COMPLETED])
    (app.folder / "a.zip").unlink()
    assert app.ask("add_download", url=server.url("/a.zip"))["ok"]
    asked = app.until(lambda: app.of(ev.ConfirmDownload))[0].download_id
    app.call("confirm", app.item(asked), True, OnDuplicate.RESUME)
    app.until(lambda: app.statuses() == [Status.COMPLETED] * 2)
    assert asked != first
    assert next(app.folder.rglob("a.zip")).read_bytes() == res.data


def test_a_very_long_list_is_quick_and_safe_to_repeat(app):
    links = [{"url": f"http://127.0.0.1:9/{n}.zip"} for n in range(5000)]
    app.call("save_queue", Queue("Other"))
    began = time.monotonic()
    assert app.ask("add_links", links=links, chosen=True)["data"]["count"] == 5000
    assert time.monotonic() - began < 3  # the extension waits 5 seconds
    app.call("pause_all")
    assert app.ask("add_links", links=links, chosen=True)["ok"]
    app.call("pause_all")
    items = app.call("snapshot").downloads
    assert len(items) == 5000
    assert len({i.queue_order for i in items}) == 5000


def test_private_leftovers_of_a_crash_are_deleted(app, server):
    server.add("/secret-name.bin", size=MB, rate=100_000)
    fields = {"url": server.url("/secret-name.bin"), "fileName": "secret-name.bin"}
    assert app.ask("add_download", **fields, private=True)["ok"]
    [part] = app.until(lambda: list(app.folder.rglob("*.tezpart")))
    assert "secret" not in part.name
    app.service.stop()
    assert not part.exists()
    part.write_bytes(b"x")  # as if the app had crashed
    video = app.folder / files.private_name()
    video.mkdir()
    (video / "media.mp4.part").write_bytes(b"x")
    other = app.folder / "mine.bin.tezpart"
    other.write_bytes(b"x")
    app.open()
    app.until(lambda: not part.exists() and not video.exists())
    assert other.exists()


def test_one_broken_schedule_does_not_stop_the_others(app, monkeypatch):
    calls = []

    def due(queues):
        calls.append(1)
        return [(999, "start"), (MAIN_QUEUE, "start")]

    app.service.stop()
    monkeypatch.setattr(Scheduler, "due", lambda self, queues: due(queues))
    app.open()
    app.until(lambda: calls and MAIN_QUEUE in [e.queue_id for e in app.of(ev.QueueStateChanged)])
    assert not app.engine._clock.done()


# ---- E8 ----


def test_e8_virus_scan_results(app, server, monkeypatch):
    async def fake(path):
        assert path.exists()
        return True, "No threats found"

    monkeypatch.setattr(scan, "scan", fake)
    settings = app.call("snapshot").settings
    settings.scan_after_download = True
    app.call("save_settings", settings)
    server.add("/a", size=10)
    app.call("add", app.new(server.url("/a")))
    assert app.until(lambda: app.of(ev.ScanFinished))[0].clean is True


async def test_e8_real_defender_with_a_harmless_file(tmp_path):
    if scan.find_scanner() is None:
        pytest.skip("Microsoft Defender is not installed")
    file = tmp_path / "harmless.txt"
    file.write_text("hello")
    clean, text = await scan.scan(file)
    if clean is None:
        pytest.skip(f"Defender cannot scan on this PC: {text}")
    assert clean is True


async def test_e8_missing_scanner(tmp_path):
    assert (await scan.scan(tmp_path, tmp_path / "none.exe"))[0] is None


def test_the_network_speed_is_sent(app, monkeypatch):
    """Two seconds with real time, but with a counter from the test."""
    from tezload.core import engine

    app.service.stop()
    count = [0]

    def read():
        count[0] += 1_000_000
        return {1: count[0]}

    monkeypatch.setattr(engine, "NetworkMeter", lambda: NetworkMeter(read))
    app.events.clear()
    app.open()
    app.until(lambda: any(e.speed > 0 for e in app.of(ev.NetworkSpeed)))
    assert app.of(ev.NetworkSpeed)[-1].speed == pytest.approx(1_000_000, rel=0.2)
