"""Builds the app and the installer: .venv/Scripts/python.exe packaging/build.py

On Ubuntu the result is dist/tezload_VERSION_amd64.deb (see linux/deb.py).

Result: dist/TezLoad-Setup.exe. Nothing is installed and no registry key is written.

--app-only        stop after building and checking the app in build/app/TezLoad
--test-root DIR   make a TEST installer instead (build/TezLoad-Test-Setup.exe). It uses its own ID,
                  its own registry branch and puts everything in DIR. Two things are still real:
                  Windows lists "TezLoad Test" under installed apps, and the installed test app uses
                  the real data folder unless TEZLOAD_HOME is set before it starts.
"""

import argparse
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import fetch_tools

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(1, str(ROOT))

from tezload import config  # noqa: E402
from tezload.branding import (  # noqa: E402
    APP_NAME,
    APP_VERSION,
    AUTHOR,
    COPYRIGHT,
    EXTENSION_ID,
    HOME_PAGE,
    HOST_NAME,
)

BUILD = ROOT / "build"
APP = BUILD / "app" / "TezLoad"
EXTENSION = BUILD / "extension"
MANIFEST = BUILD / f"{HOST_NAME}.json"
COMPILER = ROOT / "tools" / "inno" / "ISCC.exe"
EXTENSION_FILES = {".js", ".html", ".css", ".json", ".png", ".svg"}
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class BuildError(Exception):
    pass


def run(command: list, **options) -> subprocess.CompletedProcess:
    done = subprocess.run([str(part) for part in command], **options)
    if done.returncode:
        raise BuildError(f"{Path(command[0]).name} failed with code {done.returncode}")
    return done


# --- parts ---------------------------------------------------------------------------------


def _strings(value) -> list[str]:
    if isinstance(value, dict):
        return [text for item in value.values() for text in _strings(item)]
    if isinstance(value, list):
        return [text for item in value for text in _strings(item)]
    return [value] if isinstance(value, str) else []


def copy_extension(source: Path, target: Path) -> None:
    """Copy only the files a browser needs, and make sure that none is missing."""
    if target.exists():
        shutil.rmtree(target)
    for path in source.rglob("*"):
        relative = path.relative_to(source)
        hidden = any(
            part.startswith(".") or part in ("_metadata", "node_modules") for part in relative.parts
        )
        if path.is_file() and path.suffix in EXTENSION_FILES and not hidden:
            (target / relative).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target / relative)
    manifest = json.loads((target / "manifest.json").read_text("utf-8"))
    named = {
        text for text in _strings(manifest) if re.fullmatch(r"[\w./-]+\.(js|html|css|png)", text)
    }
    missing = sorted(name for name in named if not (target / name).is_file())
    if missing:
        raise BuildError(f"the extension has no {', '.join(missing)}")


def refuse_private_files(folder: Path) -> None:
    for path in folder.rglob("*"):
        if path.is_file() and path.stat().st_size < 1024 * 1024:
            if re.search(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----", path.read_bytes()):
                raise BuildError(f"{path.name} contains a private key")


def host_manifest() -> str:
    """The same content as ipc/registration.py. The installer fills in the path of the host."""
    content = {
        "name": HOST_NAME,
        "description": f"Connects the browser extension to {APP_NAME}",
        "path": "@HOST@",
        "type": "stdio",
        "allowed_origins": [f"chrome-extension://{EXTENSION_ID}/"],
    }
    return json.dumps(content, indent=2)


# --- app -----------------------------------------------------------------------------------


def build_app() -> None:
    options = ["--noconfirm", "--clean", "--log-level", "WARN"]
    options += ["--distpath", APP.parent, "--workpath", BUILD / "pyinstaller"]
    run([sys.executable, "-m", "PyInstaller", *options, HERE / "tezload.spec"], cwd=ROOT)


def modules_in(exe: Path) -> set[str]:
    from PyInstaller.archive.readers import CArchiveReader

    archive = CArchiveReader(str(exe))
    name = next(name for name in archive.toc if name.endswith(".pyz"))
    return set(archive.open_embedded_archive(name).toc)


def check_app(app: Path = APP) -> None:
    """Start the finished programs with a private data folder and look at what they do."""
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        environment = {**os.environ, "TEZLOAD_HOME": str(Path(folder) / "home")}
        if not config.WINDOWS:
            environment["QT_QPA_PLATFORM"] = "offscreen"
        check_host(app / config.program("tezload-host"), environment)
        result = Path(folder) / "result.json"
        command = [str(app / config.program("TezLoad")), "--self-check", str(result)]
        subprocess.run(command, env=environment, timeout=60, cwd=folder)
        if not result.is_file():
            raise BuildError("TezLoad.exe did not start")
        problems = json.loads(result.read_text("utf-8"))
    if problems:
        raise BuildError("TezLoad.exe is not complete:\n" + "\n".join(problems))
    print("TezLoad: every part loads")


def check_host(exe: Path, environment: dict) -> None:
    unwanted = {name for name in modules_in(exe) if name.split(".")[0] in ("PySide6", "httpx")}
    if unwanted:
        raise BuildError(f"the host contains {sorted(unwanted)[:3]}")
    options = {"env": environment, "capture_output": True, "timeout": 20}
    options["creationflags"] = NO_WINDOW
    done = subprocess.run([str(exe)], input=b"", **options)
    if (done.returncode, done.stdout, done.stderr) != (0, b"", b""):
        raise BuildError(f"the host did not end quietly: {done.returncode} {done.stderr[-500:]!r}")
    message = {"v": 1, "type": "hello", "id": "check", "extVersion": APP_VERSION, "browser": "x"}
    body = json.dumps(message).encode()
    done = subprocess.run([str(exe)], input=struct.pack("=I", len(body)) + body, **options)
    reply = json.loads(done.stdout[4:] or b"{}")
    if reply.get("error", {}).get("code") != "app_not_running":
        raise BuildError(f"the host gave a wrong answer: {done.stdout[:200]!r}")
    print("tezload-host: starts, answers and ends")


# --- installer -----------------------------------------------------------------------------


def ensure_compiler() -> Path:
    """Inno Setup, unpacked inside the project. Nothing goes into system folders."""
    if not COMPILER.is_file():
        setup = fetch_tools.fetch(fetch_tools.load_lock()["compiler"])
        options = ["/PORTABLE=1", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER"]
        run([setup, *options, f"/DIR={COMPILER.parent}"])
    return COMPILER


def compiler_command(compiler: Path, test_root: Path | None) -> list[str]:
    values = {
        "AppVersion": APP_VERSION,
        "Author": AUTHOR,
        "Copyright": COPYRIGHT,
        "HomePage": HOME_PAGE,
        "HostName": HOST_NAME,
        "BuildDir": BUILD,
        "OutDir": BUILD if test_root else ROOT / "dist",
    }
    if test_root:
        values["TestRoot"] = os.path.abspath(test_root)
    defines = [f"/D{name}={value}" for name, value in values.items()]
    return [str(compiler), "/Qp", *defines, str(HERE / "tezload.iss")]


def size_of(path: Path) -> str:
    files = path.rglob("*") if path.is_dir() else [path]
    return f"{sum(file.stat().st_size for file in files if file.is_file()) / 1024**2:.1f} MB"


def main() -> int:
    parser = argparse.ArgumentParser(description="Builds TezLoad and its installer")
    parser.add_argument("--app-only", action="store_true")
    parser.add_argument("--test-root", type=Path)
    arguments = parser.parse_args()
    sys.stdout.reconfigure(line_buffering=True)  # keeps the order right in a log file
    try:
        import notices

        tools = fetch_tools.prepare()
        notices.write()
        copy_extension(ROOT / "extension", EXTENSION)
        MANIFEST.write_text(host_manifest(), "ascii")
        build_app()
        for folder in (APP, EXTENSION):
            refuse_private_files(folder)
        check_app()
        print(f"app: {size_of(APP)}, tools: {size_of(tools)}")
        if arguments.app_only:
            return 0
        if not config.WINDOWS:
            sys.path.insert(0, str(HERE / "linux"))
            import deb

            name = deb.build(APP, tools, EXTENSION, BUILD, ROOT / "dist")
            print(f"package: {name} ({size_of(name)}), SHA-256 {fetch_tools.sha256(name)}")
            return 0
        run(compiler_command(ensure_compiler(), arguments.test_root))
    except (BuildError, fetch_tools.ToolError, subprocess.TimeoutExpired) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    name = (
        BUILD / "TezLoad-Test-Setup.exe" if arguments.test_root else ROOT / "dist/TezLoad-Setup.exe"
    )
    print(f"installer: {name} ({size_of(name)}), SHA-256 {fetch_tools.sha256(name)}")
    print("It is not signed, so Windows SmartScreen may show a warning when it is started.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
