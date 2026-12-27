"""Makes the package for Ubuntu: tezload_VERSION_amd64.deb. Started by ../build.py on Ubuntu.

/opt/tezload                    the app, the video tools, the extension and the licences
/usr/bin/tezload                a link to the app
/usr/share/applications, icons  the entry in the list of programs
"""

import os
import re
import shutil
import subprocess
from pathlib import Path

from tezload.branding import APP_ID, APP_NAME, APP_VERSION, AUTHOR, COPYRIGHT, HOME_PAGE

ROOT = Path(__file__).resolve().parents[2]
SUMMARY = "Download manager with a Chrome and Brave extension"
MENU = f"""[Desktop Entry]
Type=Application
Name={APP_NAME}
Comment={SUMMARY}
Comment[hi]=Chrome और Brave एक्सटेंशन वाला डाउनलोड मैनेजर
Comment[gu]=Chrome અને Brave એક્સ્ટેન્શન સાથેનું ડાઉનલોડ મેનેજર
Exec=/usr/bin/{APP_ID}
Icon={APP_ID}
Terminal=false
Categories=Network;FileTransfer;Qt;
Keywords=download;video;audio;
StartupWMClass={APP_NAME}
"""
# The running app saves everything when it gets this signal.
# The menu starts "TezLoad" and the command is "tezload": the process gets the name that was used.
STOP = f"""#!/bin/sh
set -e
if pkill -TERM -x '{APP_NAME}|{APP_ID}' 2>/dev/null; then
    for i in 1 2 3 4 5 6 7 8 9 10; do
        pgrep -x '{APP_NAME}|{APP_ID}' >/dev/null || break
        sleep 1
    done
fi
exit 0
"""


def build(app: Path, tools: Path, extension: Path, work: Path, out: Path) -> Path:
    stage = work / "deb"
    shutil.rmtree(stage, ignore_errors=True)
    home = stage / "opt" / APP_ID
    shutil.copytree(app, home, symlinks=True)
    shutil.copytree(tools, home / "tools" / "bin")
    shutil.copytree(extension, home / "extension")
    shutil.copyfile(ROOT / "LICENSE", home / "LICENSE.txt")
    shutil.copyfile(work / "THIRD_PARTY_NOTICES.txt", home / "THIRD_PARTY_NOTICES.txt")
    (stage / "usr" / "bin").mkdir(parents=True)
    os.symlink(f"/opt/{APP_ID}/{APP_NAME}", stage / "usr" / "bin" / APP_ID)
    share = stage / "usr" / "share"
    _write(share / "applications" / f"{APP_ID}.desktop", MENU)
    icons = ROOT / "tezload" / "ui" / "icons"
    for size in (16, 32, 48, 128):
        _copy(icons / f"icon{size}.png", share / f"icons/hicolor/{size}x{size}/apps/{APP_ID}.png")
    _copy(icons / "tezload.svg", share / f"icons/hicolor/scalable/apps/{APP_ID}.svg")
    _write(
        share / "doc" / APP_ID / "copyright",
        f"{COPYRIGHT}\n{HOME_PAGE}\n\nThe licence is in /opt/{APP_ID}/LICENSE.txt.\n"
        f"The licences of the other programs are in /opt/{APP_ID}/THIRD_PARTY_NOTICES.txt.\n",
    )
    _rights(
        stage, programs={home / APP_NAME, home / "tezload-host", *(home / "tools/bin").iterdir()}
    )
    size = sum(f.stat().st_size for f in stage.rglob("*") if f.is_file() and not f.is_symlink())
    control = {
        "Package": APP_ID,
        "Version": APP_VERSION,
        "Architecture": "amd64",
        "Maintainer": f"{AUTHOR} <147829613+mistrytejasm@users.noreply.github.com>",
        "Installed-Size": str(size // 1024),
        "Depends": ", ".join([*needed_packages(home, work), "procps", "xdg-utils"]),
        "Recommends": "gnome-keyring | kwalletmanager, fonts-noto-core, libglib2.0-bin",
        "Section": "net",
        "Priority": "optional",
        "Homepage": HOME_PAGE,
        "Description": f"{SUMMARY}\n Several connections for one file, pause and resume, queues,\n"
        " videos in the quality you choose. English, Hindi and Gujarati.\n"
        " Free for noncommercial use.",
    }
    lines = "".join(f"{name}: {value}\n" for name, value in control.items())
    _write(stage / "DEBIAN" / "control", lines)
    _write(stage / "DEBIAN" / "prerm", STOP, 0o755)
    out.mkdir(exist_ok=True)
    package = out / f"{APP_ID}_{APP_VERSION}_amd64.deb"
    package.unlink(missing_ok=True)
    options = ["-Zxz", "--root-owner-group", "--build"]
    subprocess.run(["dpkg-deb", *options, str(stage), str(package)], check=True)
    return package


def needed_packages(home: Path, work: Path) -> list[str]:
    """Let the official tool of Debian find which packages contain the libraries that we use."""
    ours = [f for f in home.rglob("*") if f.is_file() and not f.is_symlink() and _is_elf(f)]
    folders = sorted({str(f.parent) for f in ours})
    place = work / "shlibdeps"
    shutil.rmtree(place, ignore_errors=True)
    _write(
        place / "debian" / "control", f"Source: {APP_ID}\n\nPackage: {APP_ID}\nArchitecture: any\n"
    )
    command = ["dpkg-shlibdeps", "-O", "--ignore-missing-info"]
    command += [f"-l{folder}" for folder in folders] + [f"-e{f}" for f in ours]
    done = subprocess.run(command, cwd=place, capture_output=True, text=True)
    found = re.search(r"^shlibs:Depends=(.+)$", done.stdout, re.M)
    if done.returncode or not found:
        raise SystemExit(f"dpkg-shlibdeps failed:\n{done.stderr[-3000:]}")
    return found[1].split(", ")


def _is_elf(path: Path) -> bool:
    with open(path, "rb") as file:
        return file.read(4) == b"\x7fELF"


def _rights(stage: Path, programs: set[Path]) -> None:
    for path in stage.rglob("*"):
        if not path.is_symlink():
            path.chmod(0o755 if path.is_dir() or path in programs else 0o644)
    stage.chmod(0o755)


def _write(path: Path, text: str, rights: int = 0o644) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8", newline="\n")
    path.chmod(rights)


def _copy(source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
