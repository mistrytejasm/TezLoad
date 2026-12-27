"""Folders used by the app. TEZLOAD_HOME moves them, which keeps tests away from real data."""

import os
import re
import sys
from pathlib import Path

from tezload.branding import APP_ID, APP_NAME

WINDOWS = sys.platform == "win32"


def data_dir() -> Path:
    custom = os.environ.get("TEZLOAD_HOME")
    if custom:
        return Path(custom)
    if not WINDOWS:
        return _xdg("XDG_DATA_HOME", ".local/share") / APP_ID
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_NAME


def _xdg(name: str, usual: str) -> Path:
    """A base folder of the Linux desktop. The standard says that a relative value is not valid."""
    value = os.environ.get(name, "")
    return Path(value) if value.startswith("/") else Path.home() / usual


def settings_home() -> Path:
    """Linux only: where all programs keep their settings, such as ~/.config."""
    return _xdg("XDG_CONFIG_HOME", ".config")


def program(name: str) -> str:
    """The file name of a program on this system."""
    return f"{name}.exe" if WINDOWS else name


def outside_env() -> dict[str, str]:
    """The environment for other programs. On Linux the packaged app has its own library folder,
    and other programs must not load their libraries from there."""
    env = dict(os.environ)
    if not WINDOWS and is_packaged():
        original = env.pop("LD_LIBRARY_PATH_ORIG", None)
        env.pop("LD_LIBRARY_PATH", None)
        if original:
            env["LD_LIBRARY_PATH"] = original
    return env


def database_path() -> Path:
    return data_dir() / "tezload.db"


def log_dir() -> Path:
    return data_dir() / "logs"


def tools_dir() -> Path:
    return data_dir() / "tools"


def default_download_dir() -> Path:
    return _downloads_of_user() / APP_NAME


def _downloads_of_user() -> Path:
    if not WINDOWS:  # the folder has another name in other languages
        try:
            text = (settings_home() / "user-dirs.dirs").read_text("utf-8")
        except (OSError, ValueError):
            text = ""
        found = re.search(r'^XDG_DOWNLOAD_DIR="(\$HOME)?(/[^"]*)"', text, re.M)
        if found and (folder := found[2].rstrip("/")):
            return Path(str(Path.home()) + folder) if found[1] else Path(folder)
    return Path.home() / "Downloads"


def is_packaged() -> bool:
    """True inside the installed app, False when running from source."""
    return getattr(sys, "frozen", False)


def install_dir() -> Path:
    """The folder of the program, or the project folder when running from source."""
    return Path(sys.executable).parent if is_packaged() else Path(__file__).resolve().parents[1]


def extension_dir() -> Path:
    return install_dir() / "extension"


def icon_path() -> Path:
    """Packaged as data next to the code, so it is found in both cases."""
    return Path(__file__).resolve().parent / "ui" / "icons" / "tezload.ico"
