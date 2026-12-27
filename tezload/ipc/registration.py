"""Tells the browsers where the native host is. Current user only, no admin rights needed.

Key paths, checked on 2026-12-27:
- Chrome and Chromium: Chromium source, launch_context_win.cc.
- Edge: Microsoft's native messaging page. Edge also falls back to the other two.
- Brave: its source does not change Chromium's code, so it reads the Chrome key. Its own key is
  only a precaution, for a version that might look there.

Linux has no registry: each browser reads the manifest from a folder inside its own settings. Only
browsers that were started before have such a folder. Browsers from Snap or Flatpak are shut off
from other programs, so they cannot start the host.
"""

import contextlib
import json
import os
import shlex
import sys
from pathlib import Path

from tezload import config
from tezload.branding import APP_NAME, EXTENSION_ID, HOST_NAME

if config.WINDOWS:
    import winreg

ROOT = "Software" if config.WINDOWS else str(config.settings_home())
BROWSERS = {
    "Chrome": r"Google\Chrome",
    "Brave": r"BraveSoftware\Brave-Browser",
    "Edge": r"Microsoft\Edge",
    "Chromium": "Chromium",
}
FOLDERS = {  # the same browsers on Linux
    "Chrome": "google-chrome",
    "Brave": "BraveSoftware/Brave-Browser",
    "Edge": "microsoft-edge",
    "Chromium": "chromium",
}
MANIFEST = f"{HOST_NAME}.json"
BATCH = "tezload-host.bat" if config.WINDOWS else "tezload-host.sh"


def _key(root: str, browser: str) -> str:
    return rf"{root}\{BROWSERS[browser]}\NativeMessagingHosts\{HOST_NAME}"


def register(host_exe: Path, folder: Path, *, root: str = ROOT) -> list[str]:
    """Tell every browser. Returns the browsers that worked."""
    host_exe = Path(os.path.abspath(host_exe))
    if not host_exe.is_file():
        raise FileNotFoundError(host_exe)
    content = {
        "name": HOST_NAME,
        "description": f"Connects the browser extension to {APP_NAME}",
        "path": str(host_exe),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
    }
    text = json.dumps(content, indent=2)
    done = []
    if not config.WINDOWS:
        for browser in BROWSERS:
            if (Path(root) / FOLDERS[browser]).is_dir():
                with contextlib.suppress(OSError):
                    _write(_file(root, browser), text)
                    done.append(browser)
        return done
    manifest = Path(os.path.abspath(folder)) / MANIFEST
    _write(manifest, text)
    for browser in BROWSERS:
        with contextlib.suppress(OSError):  # a company policy may lock one of them
            winreg.SetValue(
                winreg.HKEY_CURRENT_USER, _key(root, browser), winreg.REG_SZ, str(manifest)
            )
            done.append(browser)
    return done


def _file(root: str, browser: str) -> Path:
    return Path(root) / FOLDERS[browser] / "NativeMessagingHosts" / MANIFEST


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(text, "utf-8")
    os.replace(temporary, path)


def unregister(*, root: str = ROOT) -> None:
    """Remove our keys, our manifest and the batch file. Nothing else is touched."""
    for browser in BROWSERS:
        if not config.WINDOWS:
            _delete_manifest(_file(root, browser))
            continue
        with contextlib.suppress(OSError):  # not there
            path = winreg.QueryValue(winreg.HKEY_CURRENT_USER, _key(root, browser))
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _key(root, browser))
            _delete_manifest(Path(path))
    with contextlib.suppress(OSError):
        (config.data_dir() / BATCH).unlink()


def _delete_manifest(path: Path) -> None:
    """It could be the file of another program, so make sure that it is really our manifest."""
    if path.name != MANIFEST:
        return
    with contextlib.suppress(OSError, ValueError):
        content = json.loads(path.read_text("utf-8"))
        if isinstance(content, dict) and content.get("name") == HOST_NAME:
            path.unlink()


def host_path() -> Path:
    """The program the browser starts. From source this is a small script."""
    if config.is_packaged():
        return config.install_dir() / config.program("tezload-host")
    path = config.data_dir() / BATCH
    script = config.install_dir() / "native_host" / "host.py"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not config.WINDOWS:
        path.write_text(
            f"#!/bin/sh\nexec {shlex.join([sys.executable, '-I', str(script)])}\n", "utf-8"
        )
        path.chmod(0o700)
        return path
    command = f'@"{sys.executable}" -I "{script}"\r\n'.replace("%", "%%")
    path.write_bytes(command.encode("oem"))  # cmd.exe reads batch files in this code page
    return path
