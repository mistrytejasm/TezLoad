"""Finds yt-dlp, Deno and ffmpeg, and reports their versions.

An updated tool lives in its own folder inside `config.tools_dir()`. `active.json` says which
folder is used and which one was used before. Replacing that one small file is the whole swap.
"""

import json
import os
import re
import secrets
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from tezload import config
from tezload.core.models import ErrorCode, ToolStatus
from tezload.engine.errors import DownloadError
from tezload.media.process import capture

PROGRAMS = {
    "yt-dlp": ("yt-dlp.exe",),
    "deno": ("deno.exe",),
    "ffmpeg": ("ffmpeg.exe", "ffprobe.exe"),
}


@dataclass(frozen=True, slots=True)
class Tools:
    ytdlp: Path
    deno: Path
    ffmpeg: Path
    ffprobe: Path


def find_tools() -> Tools:
    folders = {}
    for name in PROGRAMS:
        folder = folder_of(name)
        if folder is None:
            raise DownloadError(
                ErrorCode.TOOL, f"The video tool {name} is missing. Install it under Tools."
            )
        folders[name] = folder
    video = folders["ffmpeg"]
    return Tools(
        folders["yt-dlp"] / "yt-dlp.exe",
        folders["deno"] / "deno.exe",
        video / "ffmpeg.exe",
        video / "ffprobe.exe",
    )


def has_programs(folder: Path, name: str) -> bool:
    return all((folder / program).is_file() for program in PROGRAMS[name])


def folder_of(name: str) -> Path | None:
    """The first folder that has this tool."""
    if custom := os.environ.get("TEZLOAD_TOOLS"):
        if has_programs(Path(custom), name):
            return Path(custom)
    entry = read_state().get(name, {})
    for version in (entry.get("current"), entry.get("previous") if entry.get("current") else None):
        if version and has_programs(folder := config.tools_dir() / version["folder"], name):
            return folder
    return supplied_folder(name)


def supplied_folder(name: str) -> Path | None:
    """The copy that came with the app."""
    for folder in (config.tools_dir(), config.install_dir() / "tools" / "bin"):
        if has_programs(folder, name):
            return folder
    return None


# ---- which version is active ----


def _state_path() -> Path:
    return config.tools_dir() / "active.json"


def read_state() -> dict[str, dict]:
    """{"deno": {"current": {"folder", "version"} or None, "previous": the same}}. None means the
    copy that came with the app. A damaged file only means that this copy is used again."""
    try:
        data = json.loads(_state_path().read_text("utf-8"))
        return {
            name: {key: _version(entry.get(key)) for key in ("current", "previous")}
            for name, entry in data.items()
            if name in PROGRAMS
        }
    except (OSError, ValueError, AttributeError, TypeError, KeyError):
        return {}


def _version(value) -> dict | None:
    if value is None:
        return None
    folder, version = value["folder"], value["version"]
    if not re.fullmatch(r"[a-z-]+-[0-9a-f]{12}", folder) or not isinstance(version, str):
        raise ValueError("not our folder")
    return {"folder": folder, "version": version}


def write_state(state: dict[str, dict]) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    fresh = path.with_name(f"active-{secrets.token_hex(4)}.tmp")
    try:
        with open(fresh, "w", encoding="utf-8") as file:
            json.dump(state, file)
            file.flush()
            os.fsync(file.fileno())
        os.replace(fresh, path)
    finally:
        fresh.unlink(missing_ok=True)


def can_roll_back(name: str) -> bool:
    entry = read_state().get(name)
    if not entry or not entry["current"] and not entry["previous"]:
        return False
    if older := entry["previous"]:
        return has_programs(config.tools_dir() / older["folder"], name)
    return supplied_folder(name) is not None


# ---- versions ----

_versions: dict[tuple, str] = {}


async def version_of(name: str, folder: Path) -> str | None:
    """Ask the program itself. None means that it does not work."""
    program = folder / PROGRAMS[name][0]
    try:
        stat = program.stat()
    except OSError:
        return None
    key = (str(program), stat.st_size, stat.st_mtime_ns)
    if key not in _versions:
        option = "-version" if name == "ffmpeg" else "--version"
        try:
            done = await capture([str(program), option], limit=1024 * 1024, timeout=45)
        except DownloadError:
            return None
        found = _read_version(name, done.out.decode("utf-8", "replace"))
        if done.code != 0 or not found:
            return None
        _versions[key] = found
    return _versions[key]


def _read_version(name: str, text: str) -> str | None:
    if name == "ffmpeg":
        found = re.match(r"ffmpeg version n?([\d.]+)\S*?(?:-(\d{8}))?\s", text)
        return "-".join(filter(None, found.groups())) if found else None
    found = re.match(r"(?:deno )?(\d+(?:\.\d+)+)", text)
    return found[1] if found else None


async def _installed(name: str) -> str | None:
    folder = folder_of(name)
    if folder is None:
        return None
    current = read_state().get(name, {}).get("current")
    if current and folder == config.tools_dir() / current["folder"]:
        return current["version"]
    return await version_of(name, folder)


async def tool_status(check: bool = False, *, proxy: str | None = None) -> list[ToolStatus]:
    """check=True also asks the official release pages. A page that does not answer gives
    `latest=None`, so the other tools are still shown."""
    result = []
    for name in PROGRAMS:
        latest = None
        if check:
            from tezload.media import updater

            try:
                latest = (await updater.latest_release(name, proxy=proxy)).version
            except DownloadError:
                pass
        result.append(ToolStatus(name, await _installed(name), latest, can_roll_back(name)))
    return result


async def update_tool(
    name: str, progress: Callable[[int, int | None], None], *, proxy: str | None = None
) -> ToolStatus:
    from tezload.media import updater

    release = await updater.update(name, progress, proxy=proxy)
    return ToolStatus(name, await _installed(name), release.version, can_roll_back(name))


async def roll_back_tool(name: str) -> ToolStatus:
    """Use the version from before the last update. Calling it again goes forward again."""
    if name not in PROGRAMS or not can_roll_back(name):
        raise DownloadError(ErrorCode.TOOL, "There is no older version to go back to")
    state = read_state()
    entry = state[name]
    state[name] = {"current": entry["previous"], "previous": entry["current"]}
    try:
        write_state(state)
    except OSError as err:
        raise DownloadError(ErrorCode.DISK_ERROR, "The tool folder could not be changed") from err
    return ToolStatus(name, await _installed(name), None, can_roll_back(name))
