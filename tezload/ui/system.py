"""Small Windows jobs. They all block, so call them through Bridge.run()."""

import os
import subprocess
from pathlib import Path

# Files that run something when they are opened.
_PROGRAMS = frozenset(
    "appinstaller application appref-ms bat chm cmd com cpl exe gadget hta inf jar js jse lnk msc"
    " msi msix msixbundle msp appx appxbundle pif ps1 psm1 py pyw reg scf scr settingcontent-ms"
    " url vb vbe vbs ws wsf wsh".split()
)


class FileGone(Exception):
    message = "The file or folder is not there any more"


class NotSure(Exception):
    """A program without the internet mark. Windows would start it without any warning."""

    message = "This program was not marked as coming from the internet"


def _is_program(path: str) -> bool:
    return Path(path.rstrip(". ")).suffix[1:].lower() in _PROGRAMS


def _is_marked(path: str) -> bool:
    try:
        with open(f"{path}:Zone.Identifier", "rb"):
            return True
    except OSError:
        return False


def open_path(path: str, sure: bool = False) -> None:
    """Open a finished file or a folder. Windows itself warns before it runs a marked program."""
    if not Path(path).exists():
        raise FileGone
    if not sure and Path(path).is_file() and _is_program(path) and not _is_marked(path):
        raise NotSure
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
