"""Small Windows jobs. They all block, so call them through Bridge.run()."""

import os
import subprocess
from pathlib import Path


class FileGone(Exception):
    message = "The file or folder is not there any more"


def open_path(path: str) -> None:
    """Open a finished file or a folder. Windows itself warns before it runs a program."""
    if not Path(path).exists():
        raise FileGone
    os.startfile(path)


def show_in_folder(folder: str, name: str) -> None:
    path = Path(folder) / name
    if path.exists():
        explorer = Path(os.environ.get("WINDIR", r"C:\Windows")) / "explorer.exe"
        subprocess.Popen([str(explorer), "/select,", str(path)])
    else:
        open_path(folder)


def read_text(path: str, limit: int = 8 * 1024 * 1024) -> str:
    """Read a list of links in any usual Windows text encoding."""
    with open(path, "rb") as file:
        data = file.read(limit)
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    return data.decode("utf-8-sig", "replace")
