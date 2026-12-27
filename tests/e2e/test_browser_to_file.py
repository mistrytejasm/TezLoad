"""The whole way: a click in a real browser, the extension, the native host, the app, the file.

Nothing is replaced. The app runs as its own program with a private data folder, and the browser is
Playwright's Chromium with an empty profile. That Chromium finds the host through the "Chromium" key
of the current user, which is written for the test and removed afterwards. Chrome, Brave and Edge
have other keys, and those are never touched.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.integration.media_samples import TOOLS, make_samples
from tezload import config
from tezload.branding import EXTENSION_ID
from tezload.core.instance import AlreadyRunning
from tezload.core.models import Status
from tezload.core.service import EngineService
from tezload.ipc import pipe_client, registration

# The real functions. tests/conftest.py blocks them, but only while a test runs.
from tezload.ipc.registration import host_path, register, unregister

ROOT = Path(__file__).resolve().parents[2]
# The folder of an installed TezLoad, to test that one and not the source.
INSTALLED = Path(os.environ["TEZLOAD_APP"]) if os.environ.get("TEZLOAD_APP") else None
SOURCE = [sys.executable, "-m", "tezload.app"]
BROWSERS = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or ROOT / "tools" / "browsers")
if not list(BROWSERS.glob("chromium-*/INSTALLATION_COMPLETE")):
    pytest.skip("Playwright's Chromium is not in tools/browsers", allow_module_level=True)
sync_api = pytest.importorskip("playwright.sync_api")

MB = 1024 * 1024


def wait_for(check, seconds=20):
    end = time.monotonic() + seconds
    while not (found := check()):
        assert time.monotonic() < end, "waited too long"
        time.sleep(0.1)
    return found


def start_engine():
    service = EngineService(lambda event: None, find_login=lambda site: None)
    try:
        service.start()
    except AlreadyRunning:
        return None  # after a kill, Windows needs a moment to end the program
    return service


def with_engine(job):
    """Use the engine directly while the app is closed."""
    service = wait_for(start_engine)
    try:
        return job(lambda name, *args: service.call(name, *args).result(20))
    finally:
        service.stop()


def change_settings(**values):
    def job(call):
        settings = call("snapshot").settings
        for name, value in values.items():
            setattr(settings, name, value)
        call("save_settings", settings)

    with_engine(job)


class App:
    """The real program, started and ended like the user does it."""

    def __init__(self, folder: Path):
        self.folder = folder
        self.process = None

    def start(self):
        program = [str(INSTALLED / config.program("TezLoad"))] if INSTALLED else SOURCE
        self.process = subprocess.Popen([*program, "--minimized"], cwd=ROOT)
        wait_for(self.answers)

    def answers(self):
        assert self.process.poll() is None, "the app has ended"
        try:
            pipe_client.exchange(b'{"v":1,"type":"get_settings","id":"x"}', 1)
        except pipe_client.PipeError:
            return False
        return True

    def kill(self):
        """Like a crash: nothing can be saved any more."""
        if self.process:
            self.process.kill()
            self.process.wait(10)
            self.process = None

    def files(self):
        return sorted(p.name for p in self.folder.rglob("*") if p.is_file())


@pytest.fixture
def app(tmp_path):
    result = App(tmp_path / "files")
    change_settings(
        download_dir=str(result.folder),
        confirm_browser_downloads=False,
        wizard_done=True,
        notifications=False,
    )
    yield result
    result.kill()


def host_program() -> Path:
    return INSTALLED / config.program("tezload-host") if INSTALLED else host_path()


@pytest.fixture
def host(monkeypatch, tmp_path):
    monkeypatch.setattr(registration, "BROWSERS", {"Chromium": "Chromium"})
    if not config.WINDOWS:  # each profile has its own place, so nothing real is touched
        monkeypatch.setattr(registration, "FOLDERS", {"Chromium": "profile"})
        (tmp_path / "profile").mkdir()
        assert register(host_program(), tmp_path / "home", root=str(tmp_path)) == ["Chromium"]
        yield
        return
    import winreg

    key = registration._key(registration.ROOT, "Chromium")
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, key))
    except OSError:
        pass
    else:
        pytest.fail("TezLoad is already registered for Chromium on this PC. Remove that first.")
    try:
        assert register(host_program(), tmp_path / "home") == ["Chromium"]
        yield
    finally:
        unregister()


@pytest.fixture
def browser(host, app, tmp_path):
    extension = ROOT / "extension"
    with sync_api.sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(tmp_path / "profile"),
            channel="chromium",
            headless=True,
            args=[f"--disable-extensions-except={extension}", f"--load-extension={extension}"],
        )
        context.set_default_timeout(10_000)
        yield context
        context.close()


def worker_of(browser):
    workers = browser.service_workers
    worker = workers[0] if workers else browser.wait_for_event("serviceworker")
    assert worker.url.split("/")[2] == EXTENSION_ID
    return worker


def browser_downloads(worker):
    return worker.evaluate("chrome.downloads.search({})")


def open_page(browser, server, *names):
    links = "".join(f'<p><a id="l{i}" href="{name}">{name}</a></p>' for i, name in enumerate(names))
    server.add(
        "/page",
        data=f"<!doctype html><title>Files</title>{links}".encode(),
        content_type="text/html",
    )
    page = browser.new_page()
    page.goto(server.url("/page"))
    return page


def test_popup_says_connected(browser, app):
    app.start()
    worker_of(browser)
    popup = browser.new_page()
    popup.goto(f"chrome-extension://{EXTENSION_ID}/popup.html")
    popup.get_by_text("Connected to TezLoad").wait_for()


def test_click_becomes_a_finished_file(browser, app, server):
    """Also for a file that needs the login cookie of the browser.

    The speed is limited, because a file that is ready at once rightly stays in the browser.
    """
    res = server.add("/report.zip", size=3 * MB, cookie="session=abc", rate=MB)
    browser.add_cookies([{"name": "session", "value": "abc", "url": server.url("/")}])
    app.start()
    worker = worker_of(browser)
    open_page(browser, server, "/report.zip").click("#l0")
    target = app.folder / "Compressed" / "report.zip"
    wait_for(target.is_file)
    assert target.read_bytes() == res.data
    wait_for(lambda: browser_downloads(worker) == [])
    assert app.files() == ["report.zip"]


def test_browser_keeps_the_file_when_the_app_is_closed(browser, app, server):
    server.add("/a.zip", size=2 * MB)
    worker = worker_of(browser)
    page = open_page(browser, server, "/a.zip")
    page.click("#l0")
    done = wait_for(lambda: [d for d in browser_downloads(worker) if d["state"] == "complete"])
    assert done[0]["fileSize"] == 2 * MB
    assert app.files() == []


def test_browser_keeps_the_file_when_catching_is_off(browser, app, server):
    server.add("/a.zip", size=2 * MB)
    change_settings(capture_enabled=False)
    app.start()
    worker = worker_of(browser)
    open_page(browser, server, "/a.zip").click("#l0")
    wait_for(lambda: [d for d in browser_downloads(worker) if d["state"] == "complete"])
    assert app.files() == []


def test_crash_in_the_middle_then_resume(browser, app, server):
    res = server.add("/big.zip", size=8 * MB, rate=500_000)
    app.start()
    worker_of(browser)
    open_page(browser, server, "/big.zip").click("#l0")
    wait_for(lambda: [n for n in app.files() if n.endswith(".tezpart")])
    time.sleep(2)
    app.kill()
    res.rate = None

    def resume(call):
        (item,) = call("snapshot").downloads
        assert item.status is Status.PAUSED
        assert 0 < item.done_bytes < 8 * MB
        call("resume", item.id)
        wait_for(lambda: call("snapshot").downloads[0].status is Status.COMPLETED)

    with_engine(resume)
    assert (app.folder / "Compressed" / "big.zip").read_bytes() == res.data
    assert app.files() == ["big.zip"]


def test_picked_links_are_downloaded(browser, app, server):
    names = [f"/part{i}.zip" for i in range(3)]
    made = [server.add(name, size=200_000) for name in names]
    app.start()
    worker = worker_of(browser)
    open_page(browser, server, *names)
    tab = worker.evaluate("chrome.tabs.query({}).then(t => t.find(x => x.title === 'Files').id)")
    popup = browser.new_page()
    popup.add_init_script(f"chrome.tabs.query = async () => [{{id: {tab}}}]")
    popup.goto(f"chrome-extension://{EXTENSION_ID}/popup.html")
    with browser.expect_page() as opened:
        popup.click("#links")
    links = opened.value
    links.get_by_text("3 of 3 links shown").wait_for()
    links.click("text=Select shown")
    links.click("#send")
    links.get_by_text("3 links were sent").wait_for()
    wait_for(lambda: app.files() == [name[1:] for name in names])
    for name, res in zip(names, made, strict=True):
        assert (app.folder / "Compressed" / name[1:]).read_bytes() == res.data


@pytest.mark.skipif(
    not (TOOLS / config.program("yt-dlp")).exists(), reason="the media tools are missing"
)
def test_video_button_to_finished_video(browser, app, server, monkeypatch):
    """The page has 144p, 288p and 432p with separate sound. The best one is chosen and merged."""
    monkeypatch.setenv("TEZLOAD_TOOLS", str(TOOLS))
    server.add_folder("/hls", make_samples() / "hls")
    video = server.url("/hls/master.m3u8")
    server.add(
        "/watch",
        data=f"""<!doctype html><title>Test video</title><body style="margin:20px">
        <video id="v" style="width:480px;height:270px;background:#345">
        <source src="{video}" type="application/x-mpegURL"></video>""".encode(),
        content_type="text/html",
    )
    app.start()
    worker_of(browser)
    page = browser.new_page()
    page.goto(server.url("/watch"))
    page.wait_for_timeout(1000)
    box = page.locator("#v").bounding_box()
    page.mouse.click(box["x"] + box["width"] - 50, box["y"] + 26)
    # The list is in a closed shadow root, which only the browser's debugger can read.
    debugger = browser.new_cdp_session(page)

    def text():
        return json.dumps(debugger.send("DOM.getDocument", {"depth": -1, "pierce": True}))

    wait_for(lambda: "432p" in text(), 40)
    assert "144p" in text() and "288p" in text() and "1080p" not in text()
    page.keyboard.press("Enter")  # the best quality has the focus
    wait_for(lambda: "Sent to TezLoad" in text())
    done = wait_for(lambda: [p for p in app.folder.rglob("*.mp4") if p.parent.name == "Video"], 40)
    args = ["-v", "error", "-show_entries", "stream=codec_type,height", "-of", "json", str(done[0])]
    found = subprocess.run(
        [str(TOOLS / config.program("ffprobe")), *args], capture_output=True, timeout=30
    )
    kinds = {s["codec_type"]: s.get("height") for s in json.loads(found.stdout)["streams"]}
    assert kinds == {"video": 432, "audio": None}
    wait_for(lambda: len(app.files()) == 1)
