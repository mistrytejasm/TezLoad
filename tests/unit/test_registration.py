import contextlib
import json
import subprocess
import uuid
from pathlib import Path

import pytest

winreg = pytest.importorskip("winreg", reason="the registry is only in Windows")

from tezload import config  # noqa: E402
from tezload.branding import EXTENSION_ID, HOST_NAME  # noqa: E402
from tezload.ipc import registration  # noqa: E402

PATHS = {
    "Chrome": r"Google\Chrome",
    "Brave": r"BraveSoftware\Brave-Browser",
    "Edge": r"Microsoft\Edge",
    "Chromium": "Chromium",
}
TEST_PARENT = r"Software\TezLoadTest"


def delete_tree(path):
    with contextlib.suppress(FileNotFoundError):
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
            names = [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
        for name in names:
            delete_tree(rf"{path}\{name}")
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


@pytest.fixture
def root():
    path = rf"{TEST_PARENT}\{uuid.uuid4()}"
    yield path
    delete_tree(path)
    with contextlib.suppress(OSError):  # another test run may still use the parent
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, TEST_PARENT)


@pytest.fixture
def exe(tmp_path):
    path = tmp_path / "app folder" / "tezload-host.exe"
    path.parent.mkdir()
    path.write_bytes(b"")
    return path


def hosts_key(root, browser):
    return rf"{root}\{PATHS[browser]}\NativeMessagingHosts"


def value(path):
    try:
        return winreg.QueryValue(winreg.HKEY_CURRENT_USER, path)
    except FileNotFoundError:
        return None


def test_register_writes_the_manifest_and_every_key(root, exe, tmp_path):
    folder = tmp_path / "data"
    assert registration.register(exe, folder, root=root) == list(PATHS)
    manifest = folder / f"{HOST_NAME}.json"
    data = json.loads(manifest.read_text("utf-8"))
    assert data["name"] == HOST_NAME
    assert data["type"] == "stdio"
    assert data["path"] == str(exe)
    assert data["allowed_origins"] == [f"chrome-extension://{EXTENSION_ID}/"]
    assert data["description"]
    for browser in PATHS:
        assert value(rf"{hosts_key(root, browser)}\{HOST_NAME}") == str(manifest)


def test_registering_twice_uses_the_newest_place(root, exe, tmp_path):
    registration.register(exe, tmp_path / "one", root=root)
    registration.register(exe, tmp_path / "two", root=root)
    assert value(rf"{hosts_key(root, 'Chrome')}\{HOST_NAME}") == str(
        tmp_path / "two" / f"{HOST_NAME}.json"
    )


def test_a_missing_host_is_refused(root, tmp_path):
    with pytest.raises(FileNotFoundError):
        registration.register(tmp_path / "nothing.exe", tmp_path / "data", root=root)
    assert value(rf"{hosts_key(root, 'Chrome')}\{HOST_NAME}") is None


def test_unregister_leaves_other_programs_alone(root, exe, tmp_path):
    folder = tmp_path / "data"
    registration.register(exe, folder, root=root)
    other_file = folder / "keep.txt"
    other_file.write_text("mine")
    other_key = rf"{hosts_key(root, 'Chrome')}\com.other.host"
    winreg.SetValue(winreg.HKEY_CURRENT_USER, other_key, winreg.REG_SZ, "other.json")
    registration.unregister(root=root)
    for browser in PATHS:
        assert value(rf"{hosts_key(root, browser)}\{HOST_NAME}") is None
    assert not (folder / f"{HOST_NAME}.json").exists()
    assert value(other_key) == "other.json"
    assert other_file.exists() and exe.exists()


@pytest.mark.parametrize("name", ["notes.json", f"{HOST_NAME}.json"])
def test_unregister_never_deletes_a_file_that_is_not_our_manifest(root, tmp_path, name):
    target = tmp_path / name
    target.write_text('{"name": "something.else"}')
    key = rf"{hosts_key(root, 'Chrome')}\{HOST_NAME}"
    winreg.SetValue(winreg.HKEY_CURRENT_USER, key, winreg.REG_SZ, str(target))
    registration.unregister(root=root)
    assert target.exists()
    assert value(key) is None


def test_unregister_when_nothing_is_registered(root):
    registration.unregister(root=root)


def test_host_path_from_source_is_a_batch_file_that_starts_the_host():
    path = registration.host_path()
    assert path.parent == config.data_dir()
    assert path.suffix == ".bat"
    # No input: the host must end at once, without writing anything.
    done = subprocess.run([str(path)], input=b"", capture_output=True, timeout=20)
    assert (done.returncode, done.stdout, done.stderr) == (0, b"", b"")


def test_host_path_when_packaged(monkeypatch):
    monkeypatch.setattr(config, "is_packaged", lambda: True)
    monkeypatch.setattr(config, "install_dir", lambda: Path(r"C:\Apps\TezLoad"))
    assert registration.host_path() == Path(r"C:\Apps\TezLoad\tezload-host.exe")


def test_unregister_removes_the_batch_file(root, tmp_path):
    path = registration.host_path()
    registration.register(path, config.data_dir(), root=root)
    registration.unregister(root=root)
    assert not path.exists()
