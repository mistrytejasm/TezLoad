"""Start with the PC. Windows: one value under the current user's Run key. Linux: one small file in
the autostart folder of the user."""

import sys
from pathlib import Path

from tezload import config
from tezload.branding import APP_ID, APP_NAME

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def command() -> str:
    if config.is_packaged():
        return f'"{sys.executable}" --minimized'
    python = Path(sys.executable)
    if config.WINDOWS:
        python = config.install_dir() / ".venv" / "Scripts" / "pythonw.exe"
    return f'"{python}" -m tezload.app --minimized'


if config.WINDOWS:
    import winreg

    def set_start_with_windows(on: bool, key: str = RUN_KEY) -> None:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, key, access=winreg.KEY_SET_VALUE) as run:
            if on:
                winreg.SetValueEx(run, APP_NAME, 0, winreg.REG_SZ, command())
            else:
                try:
                    winreg.DeleteValue(run, APP_NAME)
                except FileNotFoundError:
                    pass

else:

    def set_start_with_windows(on: bool, key: str | None = None) -> None:
        """`key` is the autostart folder; tests use their own."""
        folder = Path(key) if key else config.settings_home() / "autostart"
        file = folder / f"{APP_ID}.desktop"
        if not on:
            file.unlink(missing_ok=True)
            return
        lines = ["[Desktop Entry]", "Type=Application", f"Name={APP_NAME}", f"Exec={command()}"]
        if not config.is_packaged():
            lines.append(f"Path={config.install_dir()}")
        lines += [f"Icon={APP_ID}", "X-GNOME-Autostart-enabled=true", ""]
        folder.mkdir(parents=True, exist_ok=True)
        file.write_text("\n".join(lines), "utf-8")
