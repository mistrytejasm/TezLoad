"""D1 to D6 and D8, with the real yt-dlp and ffmpeg against the local server."""

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.integration.media_samples import TOOLS, make_samples, page
from tests.server.proxy import ProxyServer
from tezload import config
from tezload.core import events as ev
from tezload.core.models import (
    Credentials,
    Download,
    ErrorCode,
    Kind,
    MediaOptions,
    RequestContext,
    Status,
)
from tezload.engine.errors import DownloadError
from tezload.engine.transfer import Env
from tezload.media import media_task, probe, process
from tezload.media.formats import split_entry
from tezload.media.probe import common_args
from tezload.media.tools import find_tools

pytestmark = pytest.mark.skipif(
    not (TOOLS / config.program("yt-dlp")).exists(), reason="the media tools are not in tools/bin"
)


@pytest.fixture(scope="session")
def samples() -> Path:
    return make_samples()


@pytest.fixture
def site(server, samples):
    for name in ("hls", "dash", "plain"):
        server.add_folder(f"/{name}", samples / name)
    server.resources["/plain/cover.jpg"].content_type = "image/jpeg"
    server.add("/page", page(server.url("/plain")), content_type="text/html")
    return server


def ffprobe(path: Path) -> dict:
    args = ["-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]
    done = subprocess.run(
        [str(TOOLS / config.program("ffprobe")), *args], capture_output=True, timeout=30
    )
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def streams(path: Path) -> dict[str, dict]:
    found = {}
    for stream in ffprobe(path)["streams"]:
        picture = stream.get("disposition", {}).get("attached_pic")
        found["picture" if picture else stream["codec_type"]] = stream
    return found


def left_behind() -> list[Path]:
    root = config.data_dir() / "media-temp"
    return list(root.iterdir()) if root.exists() else []


def running_tools(marker: str) -> str:
    """Command lines of tools that still work in this test's folder."""
    if not config.WINDOWS:
        out = subprocess.run(["ps", "-eo", "args"], capture_output=True, text=True).stdout
        return "\n".join(line for line in out.splitlines() if marker in line)
    script = (
        "Get-CimInstance Win32_Process -Filter \"Name='yt-dlp.exe' or Name='ffmpeg.exe' or "
        "Name='deno.exe'\" | ForEach-Object CommandLine"
    )
    command = ["powershell", "-NoProfile", "-Command", script]
    out = subprocess.run(command, capture_output=True, text=True, timeout=40).stdout
    return "\n".join(line for line in out.splitlines() if marker in line)


async def start(rig, url, context=None, name="clip", **options) -> Download:
    item = Download(url, name, str(rig.folder), Kind.MEDIA)
    item.media_options = MediaOptions(**options).to_dict()
    await rig.manager.add(item, context)
    return item


async def get(rig, url, context=None, name="clip", **options) -> Download:
    item = await start(rig, url, context, name, **options)
    await rig.manager.wait(item.id)
    return item


def finished(rig, item) -> Path:
    assert item.status is Status.COMPLETED, (item.error_code, item.error_text)
    path = rig.path(item)
    assert item.total_bytes == item.done_bytes == path.stat().st_size > 0
    assert item.temp_path is None
    assert not list(rig.folder.glob("*.tezpart"))
    if config.WINDOWS:
        assert "ZoneId=3" in Path(f"{path}:Zone.Identifier").read_text()
    assert left_behind() == []
    return path


# ---- D1: qualities ----


@pytest.mark.parametrize("address", ["/hls/master.m3u8", "/dash/main.mpd"])
async def test_probe_lists_exactly_the_real_qualities(site, address):
    info = await probe.probe_media(site.url(address), RequestContext())
    assert [f.height for f in info.formats if f.group == "video"] == [432, 288, 144]
    assert [f.group for f in info.formats if f.group != "video"] == ["audio"]
    if address.endswith("m3u8"):
        assert [(s.language, s.automatic) for s in info.subtitles] == [("en", False)]
        assert all(f.size_is_guess for f in info.formats if f.size)
    assert left_behind() == []


async def test_probe_errors_are_clear_and_hold_no_link(site):
    site.add("/words", b"<html>only text</html>", content_type="text/html")
    for path, code in (("/words", ErrorCode.UNSUPPORTED), ("/gone", ErrorCode.UNSUPPORTED)):
        with pytest.raises(DownloadError) as caught:
            await probe.probe_media(site.url(path + "?token=SECRET"), RequestContext())
        assert caught.value.code is code
        assert "SECRET" not in caught.value.message and "http" not in caught.value.message


async def test_a_link_that_looks_like_an_option_is_refused():
    for link in ("--exec=calc", "file:///c:/windows/win.ini", "ytsearch:cats"):
        with pytest.raises(DownloadError) as caught:
            await probe.probe_media(link, RequestContext())
        assert caught.value.code is ErrorCode.UNSUPPORTED


async def test_cancelled_probe_ends_every_process(site):
    site.add("/slow", size=1_000_000, rate=2000, content_type="text/html")
    task = asyncio.create_task(probe.probe_media(site.url("/slow"), RequestContext()))
    async with asyncio.timeout(20):
        while not any(hit.path == "/slow" for hit in site.hits):
            await asyncio.sleep(0.05)
    began = time.monotonic()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
    assert time.monotonic() - began < 5
    assert running_tools(site.url("/slow")) == ""
    assert left_behind() == []


# ---- D2 and D3: exact quality, both streams ----


@pytest.mark.parametrize("address", ["/hls/master.m3u8", "/dash/main.mpd"])
@pytest.mark.parametrize("height", [144, 288, 432])
async def test_chosen_quality_is_downloaded_and_merged(rig, site, address, height):
    info = await probe.probe_media(site.url(address), RequestContext())
    video = next(f.id for f in info.formats if f.height == height)
    audio = next(f.id for f in info.formats if f.group == "audio")
    item = await get(rig, info.url, format_ids=[video, audio])
    path = finished(rig, item)
    found = streams(path)
    assert (found["video"]["height"], found["video"]["codec_name"]) == (height, "h264")
    assert found["audio"]["codec_name"] == "aac"
    assert (path.name, 5 < float(ffprobe(path)["format"]["duration"]) < 7) == ("clip.mp4", True)
    changes = [e.status for e in rig.events if isinstance(e, ev.StatusChanged)]
    assert changes == [Status.PROBING, Status.DOWNLOADING, Status.MERGING, Status.COMPLETED]


async def test_height_rule(rig, site):
    item = await get(rig, site.url("/hls/master.m3u8"), max_height=300)
    assert streams(finished(rig, item))["video"]["height"] == 288


async def test_single_file_whose_format_is_named_like_a_type(rig, site):
    info = await probe.probe_media(site.url("/plain/both.mp4"), RequestContext())
    assert [(f.id, f.height) for f in info.formats] == [("mp4", None)]
    item = await get(rig, info.url, format_ids=["mp4"], name="")
    assert finished(rig, item).name == "both.mp4"
    webm = await get(rig, site.url("/plain/both.webm"), name="v2.0 of it")
    assert finished(rig, webm).name == "v2.0 of it.webm"


async def test_quality_that_is_gone(rig, site):
    item = await get(rig, site.url("/hls/master.m3u8"), format_ids=["9999"])
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.UNSUPPORTED)
    assert "quality" in item.error_text


async def test_wrong_height_is_not_reported_as_complete(rig, site):
    lying = site.resources["/hls/master.m3u8"]
    lying.data = lying.data.replace(b"768x432", b"3840x2160")
    item = await get(rig, site.url("/hls/master.m3u8"), max_height=2160)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.UNSUPPORTED)
    assert "432p" in item.error_text and "2160p" in item.error_text


async def test_missing_piece_is_an_error_not_a_shorter_video(rig, site):
    del site.resources["/hls/v432_003.ts"]
    item = await get(rig, site.url("/hls/master.m3u8"), max_height=432)
    assert item.status is Status.FAILED
    assert not list(rig.folder.glob("*.mp4"))


async def test_existing_file_is_kept_or_replaced(rig, site):
    rig.folder.mkdir()
    old = rig.folder / "clip.mp4"
    old.write_bytes(b"mine")
    item = await get(rig, site.url("/plain/both.mp4"))
    assert (finished(rig, item).name, old.read_bytes()) == ("clip (1).mp4", b"mine")
    again = Download(site.url("/plain/both.mp4"), "clip", str(rig.folder), Kind.MEDIA)
    again.overwrite = True
    await rig.manager.add(again)
    await rig.manager.wait(again.id)
    assert finished(rig, again) == old and old.stat().st_size > 1000


# ---- D4: audio ----


@pytest.mark.parametrize(
    ("source", "convert", "ending", "codec"),
    [
        ("both.mp4", None, ".m4a", "aac"),
        ("both.webm", None, ".opus", "opus"),
        ("both.mp4", "mp3", ".mp3", "mp3"),
        ("both.webm", "m4a", ".m4a", "aac"),
        ("both.mp4", "flac", ".flac", "flac"),
        ("both.mp4", "wav", ".wav", "pcm_s16le"),
    ],
)
async def test_audio_only(rig, site, source, convert, ending, codec):
    url = site.url(f"/plain/{source}")
    item = await get(rig, url, audio_only=True, convert_audio=convert)
    path = finished(rig, item)
    found = streams(path)
    assert (path.suffix, found["audio"]["codec_name"], "video" in found) == (ending, codec, False)


# ---- D5: subtitles, picture, tags ----


async def test_subtitles_picture_and_tags(rig, site):
    extras = {"subtitles": ["en"], "thumbnail": True, "tags": True}
    item = await get(rig, site.url("/page"), **extras)
    path = finished(rig, item)
    found = streams(path)
    assert {"video", "audio", "subtitle", "picture"} <= set(found)
    assert found["subtitle"]["tags"]["language"] == "eng"
    tags = ffprobe(path)["format"]["tags"]
    assert tags["title"].startswith("Test video")
    assert "127.0.0.1" not in json.dumps(tags)  # links can hold secrets


async def test_picture_in_audio_and_webm(rig, site):
    both = {"thumbnail": True, "tags": True}
    song = await get(rig, site.url("/page"), audio_only=True, convert_audio="mp3", **both)
    assert {"audio", "picture"} <= set(streams(finished(rig, song)))
    site.add("/webm", page(site.url("/plain"), "both.webm"), content_type="text/html")
    video = await get(rig, site.url("/webm"), **both)
    path = finished(rig, video)
    assert path.suffix == ".mkv" and "video" in streams(path)
    wav = await get(rig, site.url("/page"), audio_only=True, convert_audio="wav", **both)
    assert streams(finished(rig, wav))["audio"]["codec_name"] == "pcm_s16le"


# ---- D6: playlists ----


async def test_playlist_goes_on_after_one_failure(rig, site):
    links = ["/page", "/missing", "/plain/both.webm"]
    items = "".join(
        f"<item><title>Part {n}</title><link>{site.url(link)}</link></item>"
        for n, link in enumerate(links, 1)
    )
    feed = (
        f'<?xml version="1.0"?><rss version="2.0"><channel><title>L</title>{items}</channel></rss>'
    )
    site.add("/feed", feed.encode(), content_type="application/rss+xml")
    info = await probe.probe_media(site.url("/feed"), RequestContext())
    assert [e.title for e in info.entries] == ["Part 1", "Part 2", "Part 3"]
    downloads = [await start(rig, e.url, name=e.title, max_height=720) for e in info.entries]
    ends = [await rig.manager.wait(item.id) for item in downloads]
    assert ends == [Status.COMPLETED, Status.FAILED, Status.COMPLETED]


async def test_several_videos_inside_one_page(rig, site):
    one, two = site.url("/plain/both.mp4"), site.url("/plain/both.webm")
    body = f"<title>T</title><video src='{one}'></video><video src='{two}'></video>"
    site.add("/two", body.encode(), content_type="text/html")
    info = await probe.probe_media(site.url("/two"), RequestContext())
    assert [split_entry(e.url)[1] for e in info.entries] == [1, 2]
    second = await get(rig, info.entries[1].url)
    assert finished(rig, second).suffix == ".webm"
    whole = await get(rig, site.url("/two"))
    assert (whole.status, whole.error_code) == (Status.FAILED, ErrorCode.UNSUPPORTED)


# ---- pause, resume, limits ----


async def test_pause_stops_everything_and_resume_continues(rig, site):
    for path, res in site.resources.items():
        if path.startswith("/hls/v432_"):
            res.rate = 80_000
    item = Download(site.url("/hls/master.m3u8"), "clip", str(rig.folder), Kind.MEDIA)
    item.media_options, item.max_connections = MediaOptions(max_height=432).to_dict(), 1
    await rig.manager.add(item)
    await rig.reach(item, 350_000, timeout=40)
    await rig.manager.pause(item.id)
    assert item.status is Status.PAUSED
    work = Path(item.temp_path)
    assert work.is_dir() and work.name.endswith(".tezpart")
    assert running_tools(site.url("")) == ""
    assert left_behind() == []
    assert not list(rig.folder.glob("*.mp4"))

    # The worst moment to stop: a piece has all its bytes, but not yet its final name.
    [half] = work.glob("*-Frag*.part")
    number = int(half.name.removesuffix(".part").rpartition("Frag")[2])
    half.write_bytes(site.resources[f"/hls/v432_{number:03}.ts"].data)

    for res in site.resources.values():
        res.rate = None
    seen = len(site.hits)
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    path = finished(rig, item)
    assert streams(path)["video"]["height"] == 432
    assert 5 < float(ffprobe(path)["format"]["duration"]) < 7
    assert not [hit for hit in site.hits[seen:] if hit.path == "/hls/v432_000.ts"]


async def test_another_version_is_never_joined_to_the_old_one(rig, site, samples):
    """The site replaced the video during the pause."""
    old = site.resources["/plain/both.mp4"]
    old.rate = 60_000
    item = await start(rig, site.url("/plain/both.mp4"))
    await rig.reach(item, 50_000, timeout=30)
    await rig.manager.pause(item.id)
    fresh = (samples / "source.mp4").read_bytes()
    assert len(fresh) != len(old.data)
    site.add("/plain/both.mp4", fresh, content_type="video/mp4", etag='"v2"')
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    assert finished(rig, item).read_bytes() == fresh


async def test_half_converted_file_is_never_used(rig, site):
    """The app was ended in the middle of a conversion."""
    url = site.url("/plain/both.mp4")
    site.resources["/plain/both.mp4"].rate = 60_000
    item = await start(rig, url, audio_only=True, convert_audio="mp3")
    await rig.reach(item, 50_000, timeout=30)
    await rig.manager.pause(item.id)
    site.resources["/plain/both.mp4"].rate = None
    (Path(item.temp_path) / "media.mp3").write_bytes(b"broken")
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    assert float(ffprobe(finished(rig, item))["format"]["duration"]) > 5


async def test_speed_limit_and_change_while_running(rig, site):
    big = site.add("/big.mp4", size=3_000_000, content_type="video/mp4")
    rig.manager.set_speed_limit(100_000)
    item = await start(rig, site.url("/big.mp4"))
    await rig.reach(item, 1, timeout=30)
    began, first = time.monotonic(), rig.progress(item)
    await asyncio.sleep(3)
    speed = (rig.progress(item) - first) / (time.monotonic() - began)
    assert speed < 180_000
    rig.manager.set_speed_limit(None)
    await asyncio.wait_for(rig.manager.wait(item.id), 25)
    # All bytes came, and ffprobe then refused them because they are not a video.
    assert item.done_bytes == len(big.data)
    assert item.status is Status.FAILED
    assert any("range" in hit.headers for hit in site.hits if hit.path == "/big.mp4")


async def test_remove_deletes_only_our_own_folder(rig, site, tmp_path):
    site.resources["/plain/both.mp4"].rate = 20_000
    item = await start(rig, site.url("/plain/both.mp4"))
    await rig.reach(item, 1000, timeout=30)
    work = Path(item.temp_path)
    await rig.manager.remove(item.id)
    assert not work.exists()

    precious = tmp_path / "photos.tezpart"
    precious.mkdir()
    (precious / "a.jpg").write_bytes(b"x")
    other = Download("http://a/", "x", str(tmp_path), Kind.MEDIA, temp_path=str(precious))
    media_task.discard(other)
    assert (precious / "a.jpg").exists() and other.temp_path is None


# ---- D8 and secrets ----


async def test_protected_video_is_refused(rig, site):
    with pytest.raises(DownloadError) as caught:
        await probe.probe_media(site.url("/hls/protected.m3u8"), RequestContext())
    assert caught.value.code is ErrorCode.PROTECTED
    item = await get(rig, site.url("/hls/protected.m3u8"))
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.PROTECTED)
    assert item.error_text == "This video is protected and can't be downloaded"


async def test_protected_answer_from_a_real_site_is_refused(monkeypatch):
    async def answer(*args, **kwargs):
        only = {"format_id": "1", "ext": "mp4", "vcodec": "h264", "has_drm": True}
        return {"title": "Film", "formats": [only], "_has_drm": True}

    monkeypatch.setattr(probe, "_ask", answer)
    with pytest.raises(DownloadError) as caught:
        await probe.probe_media("https://films.example/1", RequestContext())
    assert caught.value.code is ErrorCode.PROTECTED


async def test_cookies_are_used_and_the_file_is_deleted(rig, site):
    site.resources["/page"].cookie = "session=SECRET"
    cookie = {"name": "session", "value": "SECRET", "domain": "127.0.0.1", "path": "/"}
    context = RequestContext(
        cookies=[cookie], user_agent="Browser/1", referrer="http://r.org/x?t=1"
    )
    with pytest.raises(DownloadError):
        await probe.probe_media(site.url("/page"), RequestContext())
    assert (await probe.probe_media(site.url("/page"), context)).formats
    finished(rig, await get(rig, site.url("/page"), context))
    sent = [hit.headers for hit in site.hits if hit.path == "/page"][-1]
    assert (sent["user-agent"], sent["referer"]) == ("Browser/1", "http://r.org/")
    site.resources["/page"].fail_status, site.resources["/page"].fail_times = 404, -1
    with pytest.raises(DownloadError):
        await probe.probe_media(site.url("/page"), context)
    assert left_behind() == []


async def test_secrets_are_not_on_the_command_line(site, monkeypatch):
    seen = []
    real = asyncio.create_subprocess_exec

    async def spy(*args, **kwargs):
        seen.append(" ".join(map(str, args)))
        return await real(*args, **kwargs)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", spy)
    cookie = {"name": "a", "value": "COOKIESECRET", "domain": "127.0.0.1"}
    context = RequestContext(cookies=[cookie], credentials=Credentials("USERSECRET", "PASSSECRET"))
    with ProxyServer("http", ("puser", "PROXYSECRET")) as proxy:
        address = proxy.url.replace("://", "://puser:PROXYSECRET@")
        info = await probe.probe_media(site.url("/page"), context, proxy=address)
    assert info.formats and "/page" in proxy.used
    line = " ".join(seen)
    assert "--ignore-config" in line and " -- http" in line
    assert "SECRET" not in line


async def test_leftover_cookie_files_are_removed_at_start():
    old = config.data_dir() / "media-temp" / "crashed"
    old.mkdir(parents=True)
    (old / "cookies.txt").write_text("secret")
    await process.clean_leftovers()
    assert not old.exists()


async def test_private_folder_in_use_is_not_a_leftover():
    async with process.private_folder() as folder:
        await process.clean_leftovers()
        assert folder.exists()
    assert not folder.exists()


async def test_a_lot_of_output_does_not_block():
    """More than a pipe can hold, on both pipes together."""
    ffmpeg = str(TOOLS / config.program("ffmpeg"))
    args = [ffmpeg, "-v", "trace", "-f", "lavfi", "-i", "testsrc=d=1:s=320x240"]
    done = await process.capture([*args, "-f", "rawvideo", "-"], limit=50_000_000, timeout=40)
    assert (done.code, len(done.out)) == (0, 25 * 320 * 240 * 3)
    assert len(done.err) <= process.ERROR_LIMIT
    with pytest.raises(DownloadError):
        await process.capture([*args, "-f", "rawvideo", "-"], limit=100_000, timeout=40)


async def test_tools_end_when_the_app_crashes(tmp_path):
    marker = f"crash-{tmp_path.name}"
    code = (
        "import asyncio, sys\n"
        "from tezload.media.process import running\n"
        "async def main():\n"
        "    async with running(sys.argv[1:]):\n"
        "        print('ready', flush=True)\n"
        "        await asyncio.sleep(60)\n"
        "asyncio.run(main())\n"
    )
    endless = ["-re", "-f", "lavfi", "-i", "testsrc", "-metadata", f"title={marker}"]
    command = [
        sys.executable,
        "-c",
        code,
        str(TOOLS / config.program("ffmpeg")),
        *endless,
        "-f",
        "null",
        "-",
    ]
    app = subprocess.Popen(command, stdout=subprocess.PIPE, cwd=TOOLS.parents[1])
    try:
        assert (await asyncio.to_thread(app.stdout.readline)).strip() == b"ready"
        assert marker in await asyncio.to_thread(running_tools, marker)
    finally:
        app.kill()  # no clean-up code can run
        app.wait()
        app.stdout.close()
    await asyncio.sleep(0.5)
    assert await asyncio.to_thread(running_tools, marker) == ""


async def test_private_download_leaves_nothing_on_disk(rig, site, caplog):
    """Downloads from a private browser window have a negative id."""
    caplog.set_level("DEBUG")
    url = site.url("/page?token=SECRET")
    context = RequestContext()
    await probe.probe_media(url, context)
    item = Download(url, "clip", str(rig.folder), Kind.MEDIA, id=-3)

    class Memory:
        def update(self, item):
            pass

    def set_status(item, status):
        item.status = status

    env = Env(rig.config, Memory(), rig.events.append, set_status, context=context)
    await media_task.MediaTransfer(item, env).run()
    finished(rig, item)
    assert [p for p in config.data_dir().rglob("*") if p.is_file()] == []
    assert not (config.data_dir() / "cache").exists()
    assert "SECRET" not in caplog.text
    args = common_args(find_tools(), rig.folder, url, context)
    assert "--no-cache-dir" in args
    assert process.tool_env(rig.folder)["DENO_DIR"].startswith(str(rig.folder))
