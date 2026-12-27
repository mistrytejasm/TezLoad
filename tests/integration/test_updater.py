"""D7: tool updates from a local copy of the release pages, and going back."""

import asyncio
import hashlib
import io
import json
import os
import shlex
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

from tezload import config
from tezload.core.models import ErrorCode
from tezload.engine.errors import DownloadError
from tezload.media import tools, updater

COMPILER = Path(os.environ.get("WINDIR", "C:/Windows")) / (
    "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
)
WINDOWS = config.WINDOWS
YTDLP, DENO, FFMPEG, FFPROBE = map(config.program, ("yt-dlp", "deno", "ffmpeg", "ffprobe"))
YTDLP_FILE = YTDLP if WINDOWS else "yt-dlp_linux"
DENO_FILE = f"deno-x86_64-{'pc-windows-msvc' if WINDOWS else 'unknown-linux-gnu'}.zip"
CACHE = Path(__file__).resolve().parents[1] / "media_cache" / "programs"

pytestmark = pytest.mark.skipif(
    config.WINDOWS and not COMPILER.exists(), reason="needs the .NET compiler"
)


def program(text: str) -> bytes:
    """A tiny real program that prints `text`, and waits when its name is started with "wait"."""
    if not config.WINDOWS:
        script = f'#!/bin/sh\necho {shlex.quote(text)}\n[ "$1" = wait ] && exec sleep 20\nexit 0\n'
        return script.encode()
    name = hashlib.sha256(text.encode()).hexdigest()[:12]
    target = CACHE / f"{name}.exe"
    if not target.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        source = CACHE / f"{name}.cs"
        source.write_text(
            "class P { static void Main(string[] a) { System.Console.WriteLine("
            + json.dumps(text)
            + '); if (a.Length > 0 && a[0] == "wait") System.Threading.Thread.Sleep(20000); } }'
        )
        fresh = CACHE / f"{name}.{os.getpid()}.tmp"
        subprocess.run(
            [str(COMPILER), "-nologo", f"-out:{fresh}", str(source)],
            check=True, capture_output=True, timeout=50,
        )  # fmt: skip
        os.replace(fresh, target)
    return target.read_bytes()


def zipped(files: dict[str, bytes]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as pack:
        for name, data in files.items():
            pack.writestr(name, data)
    return out.getvalue()


def ffmpeg_file(version: str) -> str:
    if WINDOWS:
        return f"ffmpeg-n{version}-latest-win64-lgpl-shared-{version}.zip"
    return f"ffmpeg-n{version}-latest-linux64-lgpl-{version}.tar.xz"


def packed(files: dict[str, bytes]) -> bytes:
    if WINDOWS:
        return zipped(files)
    out = io.BytesIO()
    with tarfile.open(fileobj=out, mode="w:xz") as pack:
        for name, data in files.items():
            entry = tarfile.TarInfo(name)
            entry.size = len(data)
            pack.addfile(entry, io.BytesIO(data))
    return out.getvalue()


def ffmpeg_archive(version: str) -> bytes:
    top = f"ffmpeg-n{version}-latest"
    text = f"ffmpeg version n{version}-5-gabc-20261226 Copyright"
    return packed(
        {
            f"{top}/bin/{FFMPEG}": program(text),
            f"{top}/bin/{FFPROBE}": program("ffprobe version 1"),
            f"{top}/bin/avcodec-63.dll": b"library",
            f"{top}/LICENSE.txt": b"LGPL",
            f"{top}/include/x.h": b"not needed",
            "../../evil.dll": b"bad",
        }
    )


class Releases:
    def __init__(self, server, monkeypatch):
        self.server = server
        monkeypatch.setattr(updater, "API", server.url("/api"))
        monkeypatch.setattr(updater, "WEB", server.url("/web"))

    def publish(self, tool, tag, asset, data, *, digest=True, sums=None, title="", repo=None):
        repo = repo or updater.SOURCES[tool].repo
        base = f"/web/{repo}/releases/download/{tag}"
        good = hashlib.sha256(data).hexdigest()
        files = {asset: data}
        if sums:
            files[sums[0]] = sums[1].replace("HASH", good).encode()
        assets = []
        for name, content in files.items():
            self.server.add(f"{base}/{name}", content)
            found = "sha256:" + hashlib.sha256(content).hexdigest() if digest else None
            url = self.server.url(f"{base}/{name}")
            assets.append(
                {"name": name, "size": len(content), "digest": found, "browser_download_url": url}
            )
        page = self.server.url(f"/web/{repo}/releases/tag/{tag}")
        answer = {"tag_name": tag, "name": title, "html_url": page, "assets": assets}
        self.server.add(
            f"/api/repos/{updater.SOURCES[tool].repo}/releases/latest", json.dumps(answer).encode()
        )
        return f"{base}/{asset}"

    def ytdlp(self, version, **options):
        options.setdefault("sums", ("SHA2-256SUMS", f"{'0' * 64}  yt-dlp\nHASH  {YTDLP_FILE}\n"))
        return self.publish("yt-dlp", version, YTDLP_FILE, program(version), **options)


@pytest.fixture
def releases(server, monkeypatch, tmp_path):
    supplied = tmp_path / "app" / "tools" / "bin"
    supplied.mkdir(parents=True)
    texts = {
        YTDLP: "2026.01.01",
        DENO: "deno 2.0.0 (stable)",
        FFMPEG: "ffmpeg version n8.0-1-gabc-20260101 Copyright",
        FFPROBE: "ffprobe version 1",
    }
    for name, text in texts.items():
        (supplied / name).write_bytes(program(text))
        (supplied / name).chmod(0o755)
    monkeypatch.setattr(config, "install_dir", lambda: tmp_path / "app")
    monkeypatch.delenv("TEZLOAD_TOOLS", raising=False)
    return Releases(server, monkeypatch)


class PowerLoss(BaseException):
    pass


def silent(done, total):
    pass


async def installed(name):
    return {s.name: s for s in await tools.tool_status(False)}[name]


async def refused(name) -> DownloadError:
    before = await installed(name)
    with pytest.raises(DownloadError) as caught:
        await tools.update_tool(name, silent)
    assert "http" not in caught.value.message
    assert await installed(name) == before
    assert not [p for p in config.tools_dir().glob("*") if p.name != "active.json"]
    return caught.value


async def test_update_and_roll_back(releases):
    assert (await installed("yt-dlp")).can_roll_back is False
    releases.ytdlp("2026.02.02")
    steps = []
    status = await tools.update_tool("yt-dlp", lambda done, total: steps.append((done, total)))
    assert (status.installed, status.latest, status.can_roll_back) == (
        "2026.02.02", "2026.02.02", True)  # fmt: skip
    assert steps[-1][0] == steps[-1][1] > 0
    assert tools.find_tools().ytdlp.is_relative_to(config.tools_dir())

    # Back to the copy that came with the app, and forward again.
    assert (await tools.roll_back_tool("yt-dlp")).installed == "2026.01.01"
    assert (await tools.roll_back_tool("yt-dlp")).installed == "2026.02.02"

    releases.ytdlp("2026.03.03")
    assert (await tools.update_tool("yt-dlp", silent)).installed == "2026.03.03"
    assert (await tools.roll_back_tool("yt-dlp")).installed == "2026.02.02"


async def test_only_two_versions_are_kept(releases):
    for month in range(2, 6):
        releases.ytdlp(f"2026.0{month}.01")
        await tools.update_tool("yt-dlp", silent)
    assert len([p for p in config.tools_dir().iterdir() if p.is_dir()]) == 2


async def test_deno_and_ffmpeg(releases):
    name = DENO_FILE
    windows_style = f"\r\nAlgorithm : SHA256\r\nHash      : HASH\r\nPath      : C:\\a\\{name}\r\n"
    data = zipped({DENO: program("deno 2.9.10 (stable)")})
    releases.publish("deno", "v2.9.10", name, data, sums=(f"{name}.sha256sum", windows_style))
    assert (await tools.update_tool("deno", silent)).installed == "2.9.10"

    asset = ffmpeg_file("9.1")
    title = "Latest Auto-Build (2026-12-26 12:40)"
    sums = ("checksums.sha256", f"HASH  {asset}\n")
    releases.publish("ffmpeg", "latest", asset, ffmpeg_archive("9.1"), sums=sums, title=title)
    status = await tools.update_tool("ffmpeg", silent)
    assert (status.installed, status.latest) == ("9.1-20261226", "9.1-20261226")
    folder = tools.find_tools().ffmpeg.parent
    library = {"avcodec-63.dll"} if WINDOWS else set()  # part of the program on Linux
    assert {p.name for p in folder.iterdir()} == {FFMPEG, FFPROBE, "LICENSE.txt"} | library


async def test_check_shows_latest_and_survives_a_missing_page(releases):
    releases.ytdlp("2026.02.02")
    found = {s.name: (s.installed, s.latest) for s in await tools.tool_status(True)}
    assert found["yt-dlp"] == ("2026.01.01", "2026.02.02")
    assert found["deno"] == ("2.0.0", None)
    assert found["ffmpeg"] == ("8.0-20260101", None)


async def test_changed_file_is_refused(releases, server):
    path = releases.ytdlp("2026.02.02")
    data = bytearray(server.resources[path].data)
    data[-1] ^= 1
    server.resources[path].data = bytes(data)
    assert (await refused("yt-dlp")).code is ErrorCode.CHECKSUM


async def test_checksum_file_that_disagrees_or_is_missing(releases):
    releases.ytdlp("2026.02.02", sums=("SHA2-256SUMS", f"{'1' * 64}  {YTDLP_FILE}\n"))
    assert (await refused("yt-dlp")).code is ErrorCode.CHECKSUM
    releases.ytdlp("2026.02.02", sums=("SHA2-256SUMS", f"{'1' * 64}  other.exe\n"))
    assert (await refused("yt-dlp")).code is ErrorCode.CHECKSUM
    releases.ytdlp("2026.02.02", sums=None, digest=False)
    assert (await refused("yt-dlp")).code is ErrorCode.CHECKSUM


async def test_release_of_another_owner_is_refused(releases, server):
    """GitHub silently follows a project to its new owner. A person must approve that first."""
    releases.ytdlp("2026.02.02", repo="someone/yt-dlp")
    error = await refused("yt-dlp")
    assert error.code is ErrorCode.TOOL and "moved" in error.message
    assert not [hit for hit in server.hits if "/download/" in hit.path]


async def test_program_that_does_not_run_is_refused(releases):
    releases.publish("yt-dlp", "2026.02.02", YTDLP_FILE, b"MZ not a program")
    assert (await refused("yt-dlp")).code is ErrorCode.TOOL


async def test_broken_archive_and_missing_program(releases):
    name = DENO_FILE
    for data in (b"PK broken", zipped({"readme.txt": b"x"})):
        releases.publish("deno", "v3.0.0", name, data)
        assert (await refused("deno")).code is ErrorCode.TOOL


@pytest.mark.parametrize("step", ["_fetch", "_unpack", "_try_out", "_switch"])
async def test_stopped_at_any_step(releases, monkeypatch, step):
    """The old version keeps working, and the next try succeeds."""
    releases.ytdlp("2026.02.02")
    await tools.update_tool("yt-dlp", silent)
    releases.ytdlp("2026.03.03")

    def power_loss(*args, **kwargs):
        raise PowerLoss

    with monkeypatch.context() as patch:
        patch.setattr(updater, step, power_loss)
        patch.setattr(updater, "delete_tree", lambda folder: False)  # nothing is tidied up
        with pytest.raises(PowerLoss):
            await updater.update("yt-dlp", silent)
    updater.busy.clear()
    assert (await installed("yt-dlp")).installed == "2026.02.02"
    assert (await tools.update_tool("yt-dlp", silent)).installed == "2026.03.03"
    assert len([p for p in config.tools_dir().iterdir() if p.is_dir()]) == 2


async def test_cancel_during_the_download(releases, server):
    path = releases.ytdlp("2026.02.02")
    server.resources[path].rate = 500
    task = asyncio.create_task(tools.update_tool("yt-dlp", silent))
    async with asyncio.timeout(10):
        while not any(hit.path == path for hit in server.hits):
            await asyncio.sleep(0.01)
    task.cancel()
    await asyncio.wait({task}, timeout=5)
    assert task.cancelled()
    assert not list(config.tools_dir().iterdir())


async def test_tool_in_use(releases):
    releases.ytdlp("2026.02.02")
    await tools.update_tool("yt-dlp", silent)
    program_path = tools.find_tools().ytdlp
    busy = subprocess.Popen([str(program_path), "wait"], stdout=subprocess.DEVNULL)
    try:
        for month in (3, 4):
            releases.ytdlp(f"2026.0{month}.01")
            status = await tools.update_tool("yt-dlp", silent)
            assert status.installed == f"2026.0{month}.01"
        assert busy.poll() is None
        # Linux may delete a file that is in use: the running program keeps it until it ends.
        assert program_path.exists() or not WINDOWS
    finally:
        busy.kill()
        busy.wait()


async def test_damaged_state_or_lost_files_fall_back(releases):
    releases.ytdlp("2026.02.02")
    await tools.update_tool("yt-dlp", silent)
    shutil.rmtree(tools.find_tools().ytdlp.parent)
    assert (await installed("yt-dlp")).installed == "2026.01.01"
    for text in ("{", "[]", '{"yt-dlp": {"current": {"folder": "../../x", "version": "1"}}}'):
        (config.tools_dir() / "active.json").write_text(text)
        assert (await installed("yt-dlp")).installed == "2026.01.01"


async def test_missing_tool_is_a_clear_error(releases, tmp_path):
    (tmp_path / "app" / "tools" / "bin" / FFPROBE).unlink()
    with pytest.raises(DownloadError) as caught:
        tools.find_tools()
    assert caught.value.code is ErrorCode.TOOL and "ffmpeg" in caught.value.message
    assert (await installed("ffmpeg")).installed is None


def test_only_approved_projects():
    assert {name: source.repo for name, source in updater.SOURCES.items()} == {
        "yt-dlp": "yt-dlp/yt-dlp",
        "deno": "denoland/deno",
        "ffmpeg": "BtbN/FFmpeg-Builds",
    }
