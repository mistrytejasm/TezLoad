"""Folders used by the app. TEZLOAD_HOME moves them, which keeps tests away from real data."""

import os
import sys
from pathlib import Path

from tezload.branding import APP_NAME


def data_dir() -> Path:
    custom = os.environ.get("TEZLOAD_HOME")
    if custom:
        return Path(custom)
    base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
    return Path(base) / APP_NAME


def database_path() -> Path:
    return data_dir() / "tezload.db"


def log_dir() -> Path:
    return data_dir() / "logs"


def tools_dir() -> Path:
    return data_dir() / "tools"


def default_download_dir() -> Path:
    return Path.home() / "Downloads" / APP_NAME


def is_packaged() -> bool:
    """True inside the installed app, False when running from source."""
    return getattr(sys, "frozen", False)


def install_dir() -> Path:
    """The folder of TezLoad.exe, or the project folder when running from source."""
    return Path(sys.executable).parent if is_packaged() else Path(__file__).resolve().parents[1]


def extension_dir() -> Path:
    return install_dir() / "extension"


def icon_path() -> Path:
    """Packaged as data next to the code, so it is found in both cases."""
    return Path(__file__).resolve().parent / "ui" / "icons" / "tezload.ico"
