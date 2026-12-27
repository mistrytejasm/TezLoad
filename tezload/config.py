"""Folders used by the app. TEZLOAD_HOME moves them, which keeps tests away from real data."""

import os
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
