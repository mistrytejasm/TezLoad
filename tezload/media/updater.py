"""Updates yt-dlp, Deno and ffmpeg from their official release pages.

Download into a new folder, compare the SHA-256, try the program, and only then replace
`active.json`. Until that last step nothing changes, and a tool that is running is never touched.
"""

import asyncio
import hashlib
import json
import lzma
import os
import re
import secrets
import tarfile
import zipfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import IO

from tezload import config
from tezload.core.models import ErrorCode, RequestContext
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError, Temporary
from tezload.engine.files import disk_error
from tezload.engine.net import HttpSession
from tezload.engine.transfer import run_to_end
from tezload.media.process import delete_tree
from tezload.media.tools import PROGRAMS, read_state, version_of, write_state

API = "https://api.github.com"
WEB = "https://github.com"
_ANSWER_LIMIT = 8 * 1024 * 1024
_FILE_LIMIT = 500 * 1024 * 1024
_UNPACKED_LIMIT = 1024 * 1024 * 1024
_HASH = re.compile(r"\b[0-9a-fA-F]{64}\b")
# What each project calls its download for this system.
if config.WINDOWS:
    _YTDLP, _DENO = "yt-dlp.exe", "deno-x86_64-pc-windows-msvc.zip"
    _FFMPEG = re.compile(r"ffmpeg-n(\d+(?:\.\d+)*)-latest-win64-lgpl-shared-\1\.zip")
    _FFMPEG_PARTS = re.compile(r"[\w.-]+/(bin/([\w-]+\.dll|ffmpeg\.exe|ffprobe\.exe)|LICENSE\.txt)")
else:
    _YTDLP, _DENO = "yt-dlp_linux", "deno-x86_64-unknown-linux-gnu.zip"
    _FFMPEG = re.compile(r"ffmpeg-n(\d+(?:\.\d+)*)-latest-linux64-lgpl-\1\.tar\.xz")
    _FFMPEG_PARTS = re.compile(r"[\w.-]+/(bin/(ffmpeg|ffprobe)|LICENSE\.txt)")


@dataclass(frozen=True, slots=True)
class Source:
    repo: str  # releases from any other project are refused
    sums: str  # name of the file with checksums; "{}" stands for the name of the download


SOURCES = {
    "yt-dlp": Source("yt-dlp/yt-dlp", "SHA2-256SUMS"),
    "deno": Source("denoland/deno", "{}.sha256sum"),
    # GitHub now sends this address on to a new owner. Such releases are refused until a person
    # has checked the new owner and changed this line.
    "ffmpeg": Source("BtbN/FFmpeg-Builds", "checksums.sha256"),
}


@dataclass(frozen=True, slots=True)
class Release:
    version: str
    asset: str
    url: str
    size: int
    digest: str | None
    sums_url: str | None


busy: set[str] = set()


def _problem(text: str, code: ErrorCode = ErrorCode.TOOL) -> DownloadError:
    return DownloadError(code, text)


def _session(proxy: str | None) -> HttpSession:
    return HttpSession(API, RequestContext(), EngineConfig(proxy=proxy))


async def latest_release(name: str, *, proxy: str | None = None) -> Release:
    if name not in SOURCES:
        raise _problem("This tool is not known")
    source = SOURCES[name]
    async with _session(proxy) as session:
        text = await _get(session, f"{API}/repos/{source.repo}/releases/latest")
    try:
        return _read_release(name, source, json.loads(text))
    except (ValueError, KeyError, TypeError, AttributeError) as err:
        raise _problem("The release page could not be understood") from err


def _read_release(name: str, source: Source, data: dict) -> Release:
    home = f"{WEB}/{source.repo}/releases/".lower()
    if not data["html_url"].lower().startswith(home):
        raise _problem(f"The {name} project has moved to a new owner, so it was not updated")
    assets = {asset["name"]: asset for asset in data["assets"]}
    if name == "ffmpeg":
        found = [match for asset in assets if (match := _FFMPEG.fullmatch(asset))]
        newest = max(found, key=lambda m: [int(n) for n in m[1].split(".")], default=None)
        day = re.search(r"\((\d{4})-(\d\d)-(\d\d)", data["name"])
        if not newest or not day:
            raise _problem("The new version has no download for this computer")
        file, version = newest[0], f"{newest[1]}-{''.join(day.groups())}"
    else:
        file = _YTDLP if name == "yt-dlp" else _DENO
        version = data["tag_name"].removeprefix("v")
    if file not in assets:
        raise _problem("The new version has no download for this computer")
    asset, sums = assets[file], assets.get(source.sums.format(file))
    urls = [entry["browser_download_url"] for entry in (asset, sums) if entry]
    if not all(url.lower().startswith(home + "download/") for url in urls):
        raise _problem("The release page points to an unexpected address")
    digest = asset.get("digest") or ""
    return Release(
        version=version,
        asset=file,
        url=urls[0],
        size=int(asset["size"]),
        digest=digest.removeprefix("sha256:").lower() if digest.startswith("sha256:") else None,
        sums_url=urls[1] if sums else None,
    )


async def _get(session: HttpSession, url: str) -> str:
    data = bytearray()
    try:
        async with session.get(url) as reply:
            async for chunk in reply.aiter_bytes():
                data += chunk
                if len(data) > _ANSWER_LIMIT:
                    raise _problem("The release page is too large")
    except Temporary as err:
        raise DownloadError(err.code, err.message) from err
    return data.decode("utf-8", "replace")


async def update(
    name: str, progress: Callable[[int, int | None], None], *, proxy: str | None = None
) -> Release:
    if name in busy:
        raise _problem("This tool is already being updated")
    busy.add(name)
    try:
        release = await latest_release(name, proxy=proxy)
        current = read_state().get(name, {}).get("current")
        if current and current["version"] == release.version:
            if await version_of(name, config.tools_dir() / current["folder"]):
                return release
        folder = config.tools_dir() / f"{name}-{secrets.token_hex(6)}"
        kept = False
        try:
            try:
                folder.mkdir(parents=True)
            except OSError as err:
                raise disk_error(err) from err
            async with _session(proxy) as session:
                expected = await _expected(session, release)
                download = folder / "download.tmp"
                actual = await _fetch(session, release, download, progress)
            if actual != expected:
                raise _problem(
                    "The downloaded tool does not match its published checksum, so it was not "
                    "installed",
                    ErrorCode.CHECKSUM,
                )
            await run_to_end(asyncio.to_thread(_unpack, name, download, folder))
            await _try_out(name, folder)
            _switch(name, folder.name, release.version)
            kept = True
        finally:
            if not kept:
                await run_to_end(asyncio.to_thread(delete_tree, folder))
        await run_to_end(asyncio.to_thread(_tidy, name))
        return release
    finally:
        busy.discard(name)


async def _expected(session: HttpSession, release: Release) -> str:
    """The published SHA-256. When it is published twice, both must be the same."""
    known = {release.digest} - {None}
    if release.sums_url:
        text = await _get(session, release.sums_url)
        known.add(_find_sum(text, release.asset))
    if len(known) != 1 or None in known:
        raise _problem(
            "The published checksums are missing or do not agree, so nothing was installed",
            ErrorCode.CHECKSUM,
        )
    return known.pop()


def _find_sum(text: str, asset: str) -> str | None:
    """Reads "<hash>  <name>" lines, and the "Hash : ... Path : ..." list that Windows writes."""
    for line in text.splitlines():
        if (found := _HASH.search(line)) and line.split()[-1].lstrip("*") == asset:
            return found[0].lower()
    hashes = _HASH.findall(text)
    paths = re.findall(r"^\s*Path\s*:\s*(.+?)\s*$", text, re.M)
    if len(hashes) == 1 and len(paths) == 1 and re.split(r"[\\/]", paths[0])[-1] == asset:
        return hashes[0].lower()
    return None


async def _fetch(session: HttpSession, release: Release, target: Path, progress) -> str:
    if not 0 < release.size <= _FILE_LIMIT:
        raise _problem("The new version has an unexpected size")
    result, done = hashlib.sha256(), 0
    try:
        with open(target, "xb") as file:
            async with session.get(release.url) as reply:
                async for chunk in reply.aiter_raw():
                    done += len(chunk)
                    if done > release.size:
                        break  # the checksum cannot match any more
                    file.write(chunk)
                    result.update(chunk)
                    progress(done, release.size)
    except Temporary as err:
        raise DownloadError(err.code, err.message) from err
    except OSError as err:
        raise disk_error(err) from err
    return result.hexdigest() if done == release.size else ""


def _unpack(name: str, download: Path, folder: Path) -> None:
    """Take only the files we need. Their folders inside the archive are ignored, so no name in it
    can lead outside our folder."""
    try:
        if name == "yt-dlp":
            os.replace(download, folder / PROGRAMS[name][0])
        else:
            left = _UNPACKED_LIMIT
            for path, size, source in _entries(name, download):
                left -= size
                if left < 0:
                    raise _problem("The new version is too large")
                with source, open(folder / PurePosixPath(path).name, "xb") as file:
                    while block := source.read(1024 * 1024):
                        file.write(block)
            download.unlink()
        for file in folder.iterdir():
            if not config.WINDOWS and file.name in PROGRAMS[name]:
                file.chmod(0o755)
            with open(file, "r+b") as data:
                os.fsync(data.fileno())
    except (
        zipfile.BadZipFile,
        tarfile.TarError,
        lzma.LZMAError,
        NotImplementedError,
        EOFError,
    ) as err:
        raise _problem("The downloaded tool is damaged") from err
    except OSError as err:
        raise disk_error(err) from err


def _entries(name: str, download: Path) -> Iterator[tuple[str, int, IO[bytes]]]:
    """The files we need: path in the archive, size, and the open file. Never links or folders."""
    if not zipfile.is_zipfile(download) and tarfile.is_tarfile(download):
        with tarfile.open(download) as pack:
            for entry in pack:
                if entry.isreg() and _needed(name, entry.name):
                    yield entry.name, entry.size, pack.extractfile(entry)
        return
    with zipfile.ZipFile(download) as pack:
        for entry in pack.infolist():
            if _needed(name, entry.filename):
                yield entry.filename, entry.file_size, pack.open(entry)


def _needed(name: str, path: str) -> bool:
    if name == "deno":
        return path == PROGRAMS["deno"][0]
    return _FFMPEG_PARTS.fullmatch(path) is not None


async def _try_out(name: str, folder: Path) -> None:
    there = all((folder / program).is_file() for program in PROGRAMS[name])
    if not there or not await version_of(name, folder):
        raise _problem("The new version does not work on this computer, so the old one is kept")


def _switch(name: str, folder: str, version: str) -> None:
    """One file is replaced, so there is either the old choice or the new one, never half."""
    state = read_state()
    old = state.get(name, {}).get("current")
    state[name] = {"current": {"folder": folder, "version": version}, "previous": old}
    try:
        write_state(state)
    except OSError as err:
        raise disk_error(err) from err


def _tidy(name: str) -> None:
    """Delete versions that are no longer needed. One that is still running stays until later."""
    entry = read_state().get(name, {})
    keep = {version["folder"] for version in entry.values() if version}
    for unfinished in config.tools_dir().glob("active-*.tmp"):
        unfinished.unlink(missing_ok=True)
    for folder in config.tools_dir().iterdir():
        if folder.name in keep or not re.fullmatch(re.escape(name) + "-[0-9a-f]{12}", folder.name):
            continue
        if not _in_use(folder):
            delete_tree(folder)


def _in_use(folder: Path) -> bool:
    """The system does not let anyone write to a program that is running."""
    try:
        for file in folder.iterdir():
            with open(file, "r+b"):
                pass
    except OSError:
        return True
    return False
