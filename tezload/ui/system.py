"""Small jobs of the desktop. They all block, so call them through Bridge.run()."""

import os
import subprocess
import threading
from pathlib import Path

from tezload import config

# Files that run something when they are opened.
_PROGRAMS = frozenset(
    "appinstaller application appref-ms bat chm cmd com cpl exe gadget hta inf jar js jse lnk msc"
    " msi msix msixbundle msp appx appxbundle pif ps1 psm1 py pyw reg scf scr settingcontent-ms"
    " url vb vbe vbs ws wsf wsh"
    " appimage bash bin deb desktop flatpakref pl rb rpm run sh snap".split()
)


class FileGone(Exception):
    message = "The file or folder is not there any more"


class NotSure(Exception):
    """A program without the internet mark. It would start without any warning.
    Linux has no such mark, so there TezLoad always asks."""

    message = "This program was not marked as coming from the internet"


def _is_program(path: str) -> bool:
    return Path(path.rstrip(". ")).suffix[1:].lower() in _PROGRAMS


def _is_marked(path: str) -> bool:
    if not config.WINDOWS:
        return False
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
    if config.WINDOWS:
        os.startfile(path)
    else:
        _start("xdg-open", str(Path(path).absolute()))


def _start(*command: str) -> None:
    """Without waiting. The helper thread only collects it when it has ended."""
    try:
        program = subprocess.Popen(
            command,
            env=config.outside_env(),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except FileNotFoundError as err:
        raise FileGone from err
    threading.Thread(target=program.wait, daemon=True).start()


def show_in_folder(folder: str, name: str) -> None:
    path = Path(folder) / name
    if path.exists() and not config.WINDOWS:
        _show_linux(path)
    elif path.exists():
        explorer = Path(os.environ.get("WINDIR", r"C:\Windows")) / "explorer.exe"
        subprocess.Popen([str(explorer), "/select,", str(path)])
    else:
        open_path(folder)


def _show_linux(path: Path) -> None:
    """Every usual file manager answers this call. Without an answer, only the folder is opened."""
    call = ["gdbus", "call", "--session", "--timeout", "5"]
    call += ["--dest", "org.freedesktop.FileManager1"]
    call += ["--object-path", "/org/freedesktop/FileManager1"]
    call += ["--method", "org.freedesktop.FileManager1.ShowItems", f"['{path.as_uri()}']", ""]
    try:
        done = subprocess.run(call, env=config.outside_env(), capture_output=True, timeout=10)
        if done.returncode == 0:
            return
    except (OSError, subprocess.TimeoutExpired):
        pass
    open_path(str(path.parent))


def read_text(path: str, limit: int = 8 * 1024 * 1024) -> str:
    """Read a list of links in any usual text encoding."""
    with open(path, "rb") as file:
        data = file.read(limit)
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    return data.decode("utf-8-sig", "replace")
