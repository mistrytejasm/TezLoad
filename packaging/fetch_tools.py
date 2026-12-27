"""Puts yt-dlp, Deno and ffmpeg in build/tools, in the exact versions of tools.lock.json.

A file with a different size or SHA-256 is refused. Earlier downloads are used again.
"""

import contextlib
import hashlib
import json
import os
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOCK = Path(__file__).with_name("tools.lock.json")
CACHE = ROOT / "tools" / "download"
OUT = ROOT / "build" / "tools"
BLOCK = 1024 * 1024


class ToolError(Exception):
    pass


def load_lock(path: Path = LOCK) -> dict:
    return json.loads(path.read_text("utf-8"))


def tools_here() -> list[dict]:
    """The tools for the system that this runs on."""
    return load_lock()["tools" if sys.platform == "win32" else "linux_tools"]


def open_link(url: str):
    return urllib.request.urlopen(url, timeout=30)


def sha256(path: Path) -> str:
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch(tool: dict, cache: Path = CACHE, open_url=open_link) -> Path:
    """Return the checked file, from the cache or from the internet."""
    path = cache / tool["url"].rsplit("/", 1)[1]
    if path.is_file() and sha256(path) == tool["sha256"]:
        return path
    cache.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".part")
    try:
        _download(tool, temporary, open_url)
        os.replace(temporary, path)
    except OSError as err:
        raise ToolError(
            f"{tool['name']} {tool['version']} could not be downloaded ({err}). "
            "If the release was deleted, choose a newer one in tools.lock.json."
        ) from err
    finally:
        temporary.unlink(missing_ok=True)
        if path.is_file() and sha256(path) != tool["sha256"]:
            path.unlink()  # an old, damaged copy
    return path


def _download(tool: dict, target: Path, open_url) -> None:
    digest, size = hashlib.sha256(), 0
    with contextlib.closing(open_url(tool["url"])) as source, open(target, "wb") as file:
        while size <= tool["size"] and (block := source.read(BLOCK)):
            file.write(block)
            digest.update(block)
            size += len(block)
    if size != tool["size"] or digest.hexdigest() != tool["sha256"]:
        raise ToolError(f"{tool['name']}: the downloaded file is not the one in tools.lock.json")


def unpack(tool: dict, source: Path, out: Path) -> None:
    """Take only the files named in the lock file. Their paths inside the archive are never used."""
    out.mkdir(parents=True, exist_ok=True)
    if "members" not in tool:
        target = out / tool.get("save_as", source.name)
        shutil.copyfile(source, target)
        target.chmod(0o755)
        return
    if ".tar." in source.name:
        with tarfile.open(source) as archive:
            wanted = {tool.get("folder", "") + name: name for name in tool["members"]}
            for entry in archive:
                if entry.isreg() and (name := wanted.pop(entry.name, None)):
                    with archive.extractfile(entry) as member, open(out / name, "wb") as file:
                        shutil.copyfileobj(member, file, BLOCK)
                    (out / name).chmod(0o755)
        if wanted:
            raise ToolError(f"{tool['name']}: {', '.join(wanted.values())} is not in the archive")
        return
    with zipfile.ZipFile(source) as archive:
        for name in tool["members"]:
            try:
                member = archive.open(tool.get("folder", "") + name)
            except KeyError:
                raise ToolError(f"{tool['name']}: {name} is not in the zip file") from None
            with member, open(out / name, "wb") as file:
                shutil.copyfileobj(member, file, BLOCK)
            (out / name).chmod(0o755)


def prepare(out: Path = OUT) -> Path:
    """Fill the folder with fresh, checked copies of every tool."""
    if out.exists():
        shutil.rmtree(out)
    for tool in tools_here():
        unpack(tool, fetch(tool), out)
        print(f"{tool['name']} {tool['version']}: checksum is correct")
    return out


def main() -> int:
    try:
        prepare()
    except ToolError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
