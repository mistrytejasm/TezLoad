"""Loads the real extension in Playwright's Chromium, with a temporary profile and a fake app."""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from tezload.branding import EXTENSION_ID

ROOT = Path(__file__).resolve().parents[2]
BROWSERS = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or ROOT / "tools" / "browsers")
SHOTS = ROOT / "build" / "scratch" / "extension-shots"
if not list(BROWSERS.glob("chromium-*/INSTALLATION_COMPLETE")):
    pytest.skip("Playwright's Chromium is not in tools/browsers", allow_module_level=True)
sync_api = pytest.importorskip("playwright.sync_api")

LINKS = "".join(f'<a href="/files/{i}.zip">File {i}</a> ' for i in range(500))
PAGE = f"""<!doctype html><title>Two videos</title><body style="margin:20px;font-family:sans-serif">
<video id="one" style="width:480px;height:270px;background:#345"></video>
<video id="two" style="width:480px;height:270px;background:#543"></video>
<p id="some"><a href="/files/1.zip">One</a> <a href="/files/2.zip#x">Two</a></p>
<p><a id="get" href="/get/report.zip">Get</a></p>
<form method="post" action="/get/form.zip"><button id="post">Post</button></form>
<script>window.pressed=0;addEventListener('keydown',()=>pressed++);
fetch('/live/master.m3u8');fetch('/live/manifest.mpd');fetch('/live/seg1.ts');</script>{LINKS}"""
PLAYING = """<!doctype html><title>Playing</title><body style="margin:20px">
<canvas id="c" hidden></canvas>
<video id="one" muted autoplay style="width:640px;height:360px"></video>
<script>const g = c.getContext('2d'); setInterval(() => g.fillRect(0, 0, 9, 9), 50);
one.srcObject = c.captureStream();</script>"""
TYPES = {
    ".m3u8": "application/vnd.apple.mpegurl",
    ".mpd": "application/dash+xml",
    ".ts": "video/mp2t",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?")[0]
        body, kind = b"x" * 800_000, TYPES.get(Path(path).suffix, "application/zip")
        if path == "/":
            body, kind = PAGE.encode(), "text/html"
        if path == "/playing":
            body, kind = PLAYING.encode(), "text/html"
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        if path.startswith("/get/"):
            self.send_header("Content-Disposition", 'attachment; filename="report.zip"')
        self.end_headers()
        if path.startswith("/get/"):  # slow enough to be paused
            for i in range(0, len(body), 20_000):
                try:
                    self.wfile.write(body[i : i + 20_000])
                    self.wfile.flush()
                except OSError:
                    return
                time.sleep(0.1)
        else:
            self.wfile.write(body)

    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.do_GET()

    def log_message(self, *args):
        pass


FAKE_APP = """() => {
  globalThis.sent = [];
  const video = (id, height, fps, videoCodec, size) => (
    {id, group: 'video', ext: 'mp4', height, width: height * 16 / 9, fps, videoCodec, size});
  const formats = [
    video('401', 2160, 60, 'av01.0', 9e8),
    video('137', 1080, 30, 'avc1.64', 3e8),
    video('136', 720, 30, 'avc1.64', 1e8),
    {...video('18', 360, 30, 'avc1', 4e7), group: 'both', audioCodec: 'mp4a'},
    {id: '140', group: 'audio', ext: 'm4a', audioCodec: 'mp4a.40.2', bitrate: 129, size: 3e6},
  ];
  const title = '<img src=x onerror=alert(1)> A test video';
  const answers = {
    hello: {appVersion: '0.1.0', protocol: 1},
    get_settings: {captureEnabled: true},
    add_download: {accepted: true},
    probe_media: {probeId: 'p1'},
    add_media: {accepted: true, asking: true},
    media_formats: {state: 'ready', title, formats, page: 0, pages: 1},
  };
  chrome.runtime.sendNativeMessage = async (host, m) => {
    sent.push(JSON.parse(JSON.stringify(m)));  // like real native messaging
    const data = m.type === 'add_links' ? {count: m.links.length} : answers[m.type];
    return {v: 1, id: m.id, ok: true, data};
  };
}"""


@pytest.fixture(scope="module")
def site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}/"
    server.shutdown()
    server.server_close()


@pytest.fixture(params=["light", "dark"])
def scheme(request):
    return request.param


@pytest.fixture
def browser(tmp_path, monkeypatch, request):
    monkeypatch.setitem(os.environ, "PLAYWRIGHT_BROWSERS_PATH", str(BROWSERS))
    SHOTS.mkdir(parents=True, exist_ok=True)
    scheme = request.getfixturevalue("scheme") if "scheme" in request.fixturenames else "light"
    with sync_api.sync_playwright() as p:
        context = p.chromium.launch_persistent_context(
            str(tmp_path / "profile"),
            channel="chromium",
            headless=True,
            color_scheme=scheme,
            viewport={"width": 1100, "height": 800},
            args=[
                f"--disable-extensions-except={ROOT / 'extension'}",
                f"--load-extension={ROOT / 'extension'}",
            ],
        )
        context.set_default_timeout(8000)
        yield context
        context.close()


def worker_of(context, fake_app=True):
    worker = (
        context.service_workers[0]
        if context.service_workers
        else context.wait_for_event("serviceworker")
    )
    assert worker.url.split("/")[2] == EXTENSION_ID
    if fake_app:
        worker.evaluate(FAKE_APP)
    return worker


def sent(worker, kind):
    return [m for m in worker.evaluate("globalThis.sent") if m["type"] == kind]


def wait_for(check, seconds=8):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = check()
        if value:
            return value
        time.sleep(0.1)
    raise AssertionError("Timed out")


def tab_id(worker):
    return worker.evaluate(
        "chrome.tabs.query({}).then(t => t.find(x => x.url?.startsWith('http')).id)"
    )


def downloads(worker):
    return worker.evaluate("chrome.downloads.search({})")


def test_video_button_and_quality_list(browser, site, scheme):
    worker = worker_of(browser)
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(site)
    page.wait_for_timeout(900)
    page.screenshot(path=SHOTS / f"buttons-{scheme}.png")
    box = page.locator("#one").bounding_box()
    page.mouse.click(box["x"] + box["width"] - 50, box["y"] + 26)
    wait_for(lambda: sent(worker, "media_formats"))
    page.wait_for_timeout(500)
    page.screenshot(path=SHOTS / f"panel-{scheme}.png")
    assert sent(worker, "probe_media")[0]["url"] == site
    assert "cookies" not in sent(worker, "probe_media")[0]
    page.keyboard.press("Enter")  # the best quality has the focus
    choice = wait_for(lambda: sent(worker, "add_media"))[0]
    assert choice["formatIds"] == ["401", "140"]
    assert page.evaluate("pressed") == 0, "the page must not see keys pressed in our list"
    assert errors == []


def test_the_list_is_ready_before_the_click(browser, site):
    worker = worker_of(browser)
    page = browser.new_page()
    page.goto(site + "playing")
    wait_for(lambda: sent(worker, "media_formats"))  # nobody has clicked
    page.wait_for_timeout(500)
    asked = len(worker.evaluate("globalThis.sent"))
    box = page.locator("#one").bounding_box()
    for _ in range(2):  # each click shows the same list at once
        page.mouse.click(box["x"] + box["width"] - 50, box["y"] + 26)
        page.wait_for_timeout(400)
        page.screenshot(path=SHOTS / "ready.png")
        assert len(worker.evaluate("globalThis.sent")) == asked
        page.keyboard.press("Escape")
    page.mouse.click(box["x"] + box["width"] - 50, box["y"] + 26)
    page.wait_for_timeout(400)
    page.keyboard.press("Enter")
    assert wait_for(lambda: sent(worker, "add_media"))[0]["formatIds"] == ["401", "140"]
    page.wait_for_timeout(300)
    page.screenshot(path=SHOTS / "sent.png")


def test_popup_options_and_links(browser, site, scheme):
    worker = worker_of(browser)
    page = browser.new_page()
    page.goto(site)
    page.wait_for_timeout(500)
    tab = tab_id(worker)
    errors = []
    base = f"chrome-extension://{EXTENSION_ID}/"

    popup = browser.new_page()
    popup.on("pageerror", lambda e: errors.append(str(e)))
    popup.set_viewport_size({"width": 340, "height": 600})
    # A popup opened as a tab would find itself as the active tab.
    popup.add_init_script(f"chrome.tabs.query = async () => [{{id: {tab}}}]")
    popup.goto(base + "popup.html")
    popup.get_by_text("Connected to TezLoad").wait_for()
    assert popup.locator("#media li").count() == 2
    popup.screenshot(path=SHOTS / f"popup-{scheme}.png")

    options = browser.new_page()
    options.on("pageerror", lambda e: errors.append(str(e)))
    options.goto(base + "options.html")
    assert not options.locator("#videoSignIn").is_checked()
    options.fill("#blockSites", "https://Example.org/x\nexample.org")
    options.get_by_role("button", name="Save", exact=True).click()
    options.get_by_text("Saved.").wait_for()
    assert options.input_value("#blockSites") == "example.org"
    options.screenshot(path=SHOTS / f"options-{scheme}.png", full_page=True)

    with browser.expect_page() as opened:
        popup.click("#links")
    links = opened.value
    links.on("pageerror", lambda e: errors.append(str(e)))
    links.get_by_text("501 of 501 links shown").wait_for()
    links.fill("#search", "49.zip")  # a port number can hold "49" too
    links.click("text=Select shown")
    links.screenshot(path=SHOTS / f"links-{scheme}.png")
    links.click("#send")
    message = wait_for(lambda: sent(worker, "add_links"))[0]
    assert len(message["links"]) == 5
    assert all("49.zip" in link["url"] for link in message["links"])
    assert errors == []


def test_hide_on_site(browser, site):
    worker = worker_of(browser)
    page = browser.new_page()
    page.goto(site)
    page.wait_for_timeout(900)
    count = "document.documentElement.querySelectorAll(':scope > div').length"
    assert page.evaluate(count) == 1
    popup = browser.new_page()
    popup.goto(f"chrome-extension://{EXTENSION_ID}/popup.html")
    popup.evaluate(
        "id => chrome.runtime.sendMessage({type: 'hide_button', tabId: id, hide: true})",
        tab_id(worker),
    )
    page.reload()
    page.wait_for_timeout(900)
    assert page.evaluate(count) == 0


def test_download_is_taken_by_the_app(browser, site):
    worker = worker_of(browser)
    page = browser.new_page()
    page.goto(site)
    page.click("#get")
    message = wait_for(lambda: sent(worker, "add_download"))[0]
    assert message["url"] == site + "get/report.zip"
    wait_for(lambda: downloads(worker) == [])


@pytest.mark.parametrize("how", ["no host", "form post", "alt"])
def test_download_stays_in_the_browser(browser, site, how):
    worker = worker_of(browser, fake_app=how != "no host")
    page = browser.new_page()
    page.goto(site)
    if how == "alt":
        page.click("#get", modifiers=["Alt"])
    else:
        page.click("#post" if how == "form post" else "#get")
    done = wait_for(lambda: [d for d in downloads(worker) if d["state"] == "complete"], 20)
    assert done[0]["bytesReceived"] == 800_000, json.dumps(done[0]["state"])
    if how != "no host":
        assert sent(worker, "add_download") == []


def test_button_can_be_moved_by_mouse_and_keyboard(browser, site):
    worker = worker_of(browser)
    page = browser.new_page()
    page.goto(site)
    page.wait_for_timeout(900)
    box = page.locator("#one").bounding_box()
    x, y = box["x"] + box["width"] - 50, box["y"] + 26
    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x - 200, y + 100, steps=5)
    page.mouse.up()
    page.wait_for_timeout(300)
    assert sent(worker, "probe_media") == [], "dragging must not open the list"
    page.keyboard.press("ArrowDown")
    page.keyboard.press("ArrowDown")
    page.mouse.click(x - 200, y + 100 + 32)
    wait_for(lambda: sent(worker, "probe_media"))
    page.wait_for_timeout(300)
    page.keyboard.press("Escape")
    page.screenshot(path=SHOTS / "moved.png")
