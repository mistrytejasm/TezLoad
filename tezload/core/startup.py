"""Start with Windows: one value under the current user's Run key."""

import sys
import winreg

from tezload import config
from tezload.branding import APP_NAME

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def command() -> str:
    if config.is_packaged():
        return f'"{sys.executable}" --minimized'
    python = config.install_dir() / ".venv" / "Scripts" / "pythonw.exe"
    return f'"{python}" -m tezload.app --minimized'


def set_start_with_windows(on: bool, key: str = RUN_KEY) -> None:
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key, access=winreg.KEY_SET_VALUE) as run:
        if on:
            winreg.SetValueEx(run, APP_NAME, 0, winreg.REG_SZ, command())
        else:
            try:
                winreg.DeleteValue(run, APP_NAME)
            except FileNotFoundError:
                pass
