"""Writes THIRD_PARTY_NOTICES.txt: every program and library we ship, with its licence and source.

Python packages: the texts come from the installed packages. Everything else: packaging/licenses.
"""

import re
import sys
from importlib import metadata
from pathlib import Path

from fetch_tools import tools_here

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TEXTS = HERE / "licenses"
OUT = ROOT / "build" / "THIRD_PARTY_NOTICES.txt"
LINE = "=" * 78
QT = {"pyside6-essentials", "shiboken6"}  # described in their own part
LICENCE_FILE = re.compile(r"(^|/)(licen[cs]e|copying|notice)[^/]*$", re.I)


def shipped_packages() -> dict[str, metadata.Distribution]:
    """The packages the app needs, and the ones those need. Test tools are not included."""
    found = {}
    waiting = _app_requirements()
    while waiting:
        name, extras = waiting.pop()
        key = re.sub(r"[-_.]+", "-", name).lower()
        if key in found:
            continue
        found[key] = metadata.distribution(name)
        waiting += _needed(found[key].requires or [], extras)
    return dict(sorted(found.items()))


def _app_requirements() -> list[tuple[str, set[str]]]:
    import tomllib

    project = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))["project"]
    return _needed(project["dependencies"], set())


def _needed(lines: list[str], extras: set[str]) -> list[tuple[str, set[str]]]:
    from packaging.requirements import Requirement  # the PyPI package, not this folder

    needed = []
    for requirement in map(Requirement, lines):
        marker = requirement.marker
        if marker is None or any(marker.evaluate({"extra": extra}) for extra in extras | {""}):
            needed.append((requirement.name, requirement.extras))
    return needed


def _package(name: str, package: metadata.Distribution) -> str:
    info = package.metadata
    links = [link.split(",", 1)[1].strip() for link in info.get_all("Project-URL") or []]
    texts = [
        package.locate_file(file).read_text("utf-8")
        for file in package.files or []
        if ".dist-info/" in file.as_posix() and LICENCE_FILE.search(file.as_posix())
    ]
    if not texts:
        raise RuntimeError(f"{name} has no licence file: add one to packaging/licenses")
    source = info.get("Home-page") or next(iter(links), f"https://pypi.org/project/{name}/")
    return _part(f"{name} {package.version}", f"Source: {source}", *texts)


def _part(title: str, intro: str, *texts: str) -> str:
    body = "\n\n".join(text.replace("\r\n", "\n").strip("\n") for text in texts)
    return f"{LINE}\n{title}\n{LINE}\n{intro}\n\n{body}\n"


def _text(name: str) -> str:
    return (TEXTS / name).read_text("utf-8")


def _python_licence() -> str:
    base = Path(sys.base_prefix)
    places = [base, base / "lib" / f"python{sys.version_info[0]}.{sys.version_info[1]}"]
    return (
        next(p for p in places if (p / "LICENSE.txt").is_file())
        .joinpath("LICENSE.txt")
        .read_text("utf-8")
    )


def create() -> str:
    tools = {tool["name"]: tool for tool in tools_here()}
    packages = shipped_packages()
    qt = packages["pyside6-essentials"].version
    ffmpeg = tools["ffmpeg"]
    commit = re.search(r"-g([0-9a-f]+)-", ffmpeg["version"])[1]
    python = ".".join(map(str, sys.version_info[:3]))
    release = python.replace(".", "")
    parts = [
        "Third-party software in TezLoad\n\n"
        "TezLoad contains the programs and libraries below. Each one belongs to its own authors\n"
        "and has its own licence. TezLoad uses yt-dlp, Deno and ffmpeg as separate programs.\n"
        "The Qt libraries are separate files in the PySide6 folder inside _internal: you may\n"
        "replace them with your own compatible build, and study how TezLoad works with them.\n",
        _part(
            f"Qt {qt}, PySide6 {qt} and Shiboken6 {qt}",
            "Licence: GNU Lesser General Public License, version 3 (LGPL-3.0-only).\n"
            "The full LGPL and GPL texts are at the end of this file.\n"
            "Source code of Qt:      "
            f"https://download.qt.io/official_releases/qt/{qt.rsplit('.', 1)[0]}/{qt}/\n"
            "Source code of PySide6: "
            f"https://download.qt.io/official_releases/QtForPython/pyside6/\n"
            "TezLoad uses the official, unchanged files from https://pypi.org/project/PySide6/.\n"
            "Qt itself contains the software listed here:",
            _text("Qt-third-party.txt"),
        ),
        _part(
            f"ffmpeg {ffmpeg['version']}",
            "Licence: GNU Lesser General Public License, version 3 or later. This build uses\n"
            "--enable-version3 and has neither --enable-gpl nor --enable-nonfree; the GPL parts\n"
            "(such as x264 and x265) are switched off. The files are unchanged.\n"
            f"File:           {ffmpeg['url']}\n"
            f"Source code:    https://github.com/FFmpeg/FFmpeg/tree/{commit}\n"
            "Build recipe:   https://github.com/BtbN/FFmpeg-Builds",
            _text("ffmpeg-libraries.txt"),
        ),
        _part(
            f"yt-dlp {tools['yt-dlp']['version']}",
            "Licence of yt-dlp itself: The Unlicense. The bundled yt-dlp.exe also contains parts\n"
            "under other licences, including GPLv3+, so yt-dlp.exe as a whole is under GPLv3+.\n"
            "Source code: https://github.com/yt-dlp/yt-dlp/releases/tag/"
            f"{tools['yt-dlp']['version']}",
            _text("yt-dlp.txt"),
            _text("yt-dlp-third-party.txt"),
        ),
        _part(
            f"Deno {tools['deno']['version']}",
            "Licence: MIT. Deno also contains V8 and other libraries; their licences are in the\n"
            "source code.\n"
            f"Source code: https://github.com/denoland/deno/tree/v{tools['deno']['version']}",
            _text("deno.txt"),
        ),
        _part(
            f"Python {python}",
            f"Source code: https://www.python.org/downloads/release/python-{release}/\n"
            "This text also covers the libraries inside Python, such as OpenSSL, and the\n"
            "Microsoft Visual C++ runtime files.",
            _python_licence(),
        ),
        *(_package(name, package) for name, package in packages.items() if name not in QT),
        _package("pyinstaller", metadata.distribution("pyinstaller")),
        _part("GNU Lesser General Public License, version 3", "", _text("LGPL-3.0.txt")),
        _part("GNU General Public License, version 3", "", _text("GPL-3.0.txt")),
        _part("Apache License, version 2.0", "", _text("Apache-2.0.txt")),
        _part("Unicode License, version 3", "", _text("Unicode-3.0.txt")),
        _part("Creative Commons Zero, version 1.0", "", _text("CC0-1.0.txt")),
    ]
    return "\n\n".join(parts)


def write(path: Path = OUT) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(create(), "utf-8", newline="\r\n")  # opens well in every Windows editor
    return path


if __name__ == "__main__":
    print(write())
