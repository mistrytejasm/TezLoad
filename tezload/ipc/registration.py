"""Tells the browsers where the native host is. Current user only, no admin rights needed.

Key paths, checked on 2026-12-27:
- Chrome and Chromium: Chromium source, launch_context_win.cc.
- Edge: Microsoft's native messaging page. Edge also falls back to the other two.
- Brave: its source does not change Chromium's code, so it reads the Chrome key. Its own key is
  only a precaution, for a version that might look there.
"""

import contextlib
import json
import os
import sys
import winreg
from pathlib import Path

from tezload import config
from tezload.branding import APP_NAME, EXTENSION_ID, HOST_NAME

ROOT = "Software"
BROWSERS = {
    "Chrome": r"Google\Chrome",
    "Brave": r"BraveSoftware\Brave-Browser",
    "Edge": r"Microsoft\Edge",
    "Chromium": "Chromium",
}
MANIFEST = f"{HOST_NAME}.json"
BATCH = "tezload-host.bat"


def _key(root: str, browser: str) -> str:
    return rf"{root}\{BROWSERS[browser]}\NativeMessagingHosts\{HOST_NAME}"


def register(host_exe: Path, folder: Path, *, root: str = ROOT) -> list[str]:
    """Write the manifest and the keys. Returns the browsers that worked."""
    host_exe = Path(os.path.abspath(host_exe))
    if not host_exe.is_file():
        raise FileNotFoundError(host_exe)
    manifest = Path(os.path.abspath(folder)) / MANIFEST
    content = {
        "name": HOST_NAME,
        "description": f"Connects the browser extension to {APP_NAME}",
        "path": str(host_exe),
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
    }
    manifest.parent.mkdir(parents=True, exist_ok=True)
    temporary = manifest.with_suffix(".tmp")
    temporary.write_text(json.dumps(content, indent=2), "utf-8")
    os.replace(temporary, manifest)
    done = []
    for browser in BROWSERS:
        with contextlib.suppress(OSError):  # a company policy may lock one of them
            winreg.SetValue(
                winreg.HKEY_CURRENT_USER, _key(root, browser), winreg.REG_SZ, str(manifest)
            )
            done.append(browser)
    return done


def unregister(*, root: str = ROOT) -> None:
    """Remove our keys, our manifest and the batch file. Nothing else is touched."""
    for browser in BROWSERS:
        with contextlib.suppress(OSError):  # not there
            path = winreg.QueryValue(winreg.HKEY_CURRENT_USER, _key(root, browser))
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, _key(root, browser))
            _delete_manifest(Path(path))
    with contextlib.suppress(OSError):
        (config.data_dir() / BATCH).unlink()


def _delete_manifest(path: Path) -> None:
    """The registry could name any file, so make sure that it is really our manifest."""
    if path.name != MANIFEST:
        return
    with contextlib.suppress(OSError, ValueError):
        content = json.loads(path.read_text("utf-8"))
        if isinstance(content, dict) and content.get("name") == HOST_NAME:
            path.unlink()


def host_path() -> Path:
    """The program the browser starts. From source this is a small batch file."""
    if config.is_packaged():
        return config.install_dir() / "tezload-host.exe"
    path = config.data_dir() / BATCH
    script = config.install_dir() / "native_host" / "host.py"
    command = f'@"{sys.executable}" -I "{script}"\r\n'.replace("%", "%%")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(command.encode("oem"))  # cmd.exe reads batch files in this code page
    return path
