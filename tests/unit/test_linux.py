"""The Linux side of the system parts. They run only on Linux; Windows has its own tests."""

import json
import os
import signal
import socket
import stat
import subprocess
import sys

import pytest

if sys.platform == "win32":
    pytest.skip("only for Linux", allow_module_level=True)

from tezload import config
from tezload.branding import EXTENSION_ID, HOST_NAME
from tezload.core import network, power, startup
from tezload.core.instance import InstanceLock
from tezload.core.models import AfterAction
from tezload.engine import files
from tezload.ipc import registration, unixsec
from tezload.ui import i18n, system

REAL_POWER = power.run  # tests/conftest.py replaces it


# --- folders --------------------------------------------------------------------


def test_data_and_settings_follow_the_desktop_standard(monkeypatch, tmp_path):
    monkeypatch.delenv("TEZLOAD_HOME")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    assert config.data_dir() == tmp_path / "tezload"
    monkeypatch.setenv("XDG_DATA_HOME", "not/absolute")
    monkeypatch.setenv("HOME", "/home/me")
    assert str(config.data_dir()) == "/home/me/.local/share/tezload"


@pytest.mark.parametrize(
    ("line", "folder"),
    [
        ('XDG_DOWNLOAD_DIR="$HOME/Herunterladen"', "/home/me/Herunterladen"),
        ('XDG_DOWNLOAD_DIR="/data/files/"', "/data/files"),
        ('XDG_DOWNLOAD_DIR="$HOME/"', "/home/me/Downloads"),
        ("# nothing", "/home/me/Downloads"),
    ],
)
def test_the_downloads_folder_of_the_user(monkeypatch, tmp_path, line, folder):
    (tmp_path / "user-dirs.dirs").write_text(line + "\n")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("HOME", "/home/me")
    assert str(config._downloads_of_user()) == folder


def test_other_programs_do_not_get_our_libraries(monkeypatch):
    monkeypatch.setattr(config, "is_packaged", lambda: True)
    monkeypatch.setenv("LD_LIBRARY_PATH", "/opt/tezload/_internal")
    monkeypatch.delenv("LD_LIBRARY_PATH_ORIG", raising=False)
    assert "LD_LIBRARY_PATH" not in config.outside_env()
    monkeypatch.setenv("LD_LIBRARY_PATH_ORIG", "/usr/special")
    assert config.outside_env()["LD_LIBRARY_PATH"] == "/usr/special"


def test_the_settings_folder_is_private(tmp_path):
    folder = tmp_path / "data"
    folder.mkdir(mode=0o755)
    with InstanceLock(folder / "engine.lock"):
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700


# --- files ----------------------------------------------------------------------


def test_a_rename_never_replaces_a_file(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.write_text("mine")
    new.write_text("other")
    with pytest.raises(FileExistsError):
        files._rename_new(old, new)
    assert (old.read_text(), new.read_text()) == ("mine", "other")
    new.unlink()
    files._rename_new(old, new)
    assert new.read_text() == "mine" and not old.exists()


def test_long_gujarati_names_fit(tmp_path):
    name, part = files.reserve(tmp_path, "ગુજરાતી " * 40 + ".pdf")
    assert name.endswith(".pdf") and part.exists()
    assert len(os.fsencode(part.name)) <= 255


# --- system ---------------------------------------------------------------------


def test_start_with_the_desktop(tmp_path):
    startup.set_start_with_windows(True, tmp_path / "autostart")
    text = (tmp_path / "autostart" / "tezload.desktop").read_text()
    assert "Type=Application" in text and "--minimized" in text
    startup.set_start_with_windows(False, tmp_path / "autostart")
    startup.set_start_with_windows(False, tmp_path / "autostart")
    assert not list((tmp_path / "autostart").iterdir())


def test_power_uses_systemd(monkeypatch):
    seen = []
    monkeypatch.setattr(subprocess, "run", lambda command, **options: seen.append(command))
    for action in AfterAction:
        REAL_POWER(action)
    assert sorted(seen) == [["systemctl", "poweroff"], ["systemctl", "suspend"]]


def test_only_real_adapters_are_counted(tmp_path):
    for number, (name, real) in enumerate([("eth0", True), ("lo", False), ("tun0", False)], 1):
        (tmp_path / name / "statistics").mkdir(parents=True)
        (tmp_path / name / "ifindex").write_text(f"{number}\n")
        (tmp_path / name / "statistics" / "rx_bytes").write_text("500\n")
        if real:
            (tmp_path / name / "device").mkdir()
    assert network._received_linux(tmp_path) == {1: 500}
    assert network._received_linux(tmp_path / "none") is None


def test_programs_are_never_opened_without_a_question(tmp_path, monkeypatch):
    opened = []
    monkeypatch.setattr(system, "_start", lambda *command: opened.append(command))
    for name in ("a.sh", "a.desktop", "a.AppImage", "a.deb", "a.py", "a.jar"):
        (tmp_path / name).write_text("x")
        with pytest.raises(system.NotSure):
            system.open_path(str(tmp_path / name))
    assert not opened
    (tmp_path / "-a.pdf").write_text("x")
    monkeypatch.chdir(tmp_path)
    system.open_path("-a.pdf")  # must not become an option of xdg-open
    assert opened == [("xdg-open", str(tmp_path / "-a.pdf"))]


def test_texts_do_not_talk_about_windows():
    for code in i18n.LANGUAGES:
        i18n.set_language(code)
        for key in ("theme.system", "settings.proxy_system", "settings.start_with_windows"):
            assert "Windows" not in i18n.tr(key)
    i18n.set_language("en")


# --- browser connection ---------------------------------------------------------


@pytest.fixture
def host(tmp_path):
    path = tmp_path / "app folder" / "tezload-host"
    path.parent.mkdir()
    path.write_text("")
    return path


def test_only_browsers_that_exist_are_connected(tmp_path, host):
    home = tmp_path / "config"
    (home / "google-chrome").mkdir(parents=True)
    (home / "BraveSoftware" / "Brave-Browser").mkdir(parents=True)
    done = registration.register(host, tmp_path, root=str(home))
    assert done == ["Chrome", "Brave"]
    assert not (home / "chromium").exists()
    file = home / "google-chrome" / "NativeMessagingHosts" / f"{HOST_NAME}.json"
    data = json.loads(file.read_text())
    assert (data["name"], data["path"], data["type"]) == (HOST_NAME, str(host), "stdio")
    assert data["allowed_origins"] == [f"chrome-extension://{EXTENSION_ID}/"]
    other = file.with_name("com.other.json")
    other.write_text("{}")
    registration.unregister(root=str(home))
    assert not file.exists() and other.exists()


def test_the_script_from_source_starts_the_host():
    path = registration.host_path()
    done = subprocess.run([str(path)], input=b"", capture_output=True, timeout=20)
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", b"")
    assert stat.S_IMODE(path.stat().st_mode) == 0o700


def test_the_socket_is_private():
    folder = os.path.dirname(unixsec.address("x"))
    info = os.stat(folder)
    assert info.st_uid == os.getuid() and not info.st_mode & 0o077


def test_a_socket_that_a_crash_left_behind_is_replaced():
    name = f"tezload-test-{os.getpid()}"
    path = unixsec.address(name)
    with socket.socket(socket.AF_UNIX) as old:
        old.bind(path)
        old.listen()
        with pytest.raises(OSError):
            with unixsec.reserve_pipe(name):
                pass
    assert os.path.exists(path)
    with unixsec.reserve_pipe(name):
        assert not os.path.exists(path)


# --- the end of the session -------------------------------------------------------


def test_a_signal_saves_and_ends_the_app(tmp_path):
    env = {**os.environ, "TEZLOAD_HOME": str(tmp_path / "h"), "QT_QPA_PLATFORM": "offscreen"}
    app = subprocess.Popen([sys.executable, "-m", "tezload.app", "--minimized"], env=env)
    try:
        for _ in range(100):
            if (tmp_path / "h" / "tezload.db").exists():
                break
            with pytest.raises(subprocess.TimeoutExpired):
                app.wait(0.1)
        with pytest.raises(subprocess.TimeoutExpired):
            app.wait(2)
        app.send_signal(signal.SIGTERM)
        assert app.wait(15) == 0
    finally:
        app.kill()
