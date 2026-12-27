"""The build scripts. No internet, no installing: the real build checks the rest by itself."""

import hashlib
import importlib.util
import io
import json
import re
import sys
import tarfile
import uuid
import zipfile
from pathlib import Path

import pytest

from tezload.branding import APP_VERSION, AUTHOR, COPYRIGHT, EXTENSION_ID, HOST_NAME
from tezload.ipc import registration

only_windows = pytest.mark.skipif(sys.platform != "win32", reason="only for Windows")
ROOT = Path(__file__).resolve().parents[2]
FOLDER = ROOT / "packaging"


def load(name):
    """By path, because "packaging" and "build" are also names of other packages."""
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, FOLDER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


fetch_tools = load("fetch_tools")
notices = load("notices")
bundle_rules = load("bundle_rules")
build = load("build")

SCRIPT = (FOLDER / "tezload.iss").read_text("utf-8")
HELPERS = (FOLDER / "helpers.iss").read_text("utf-8")


# --- tools ---------------------------------------------------------------------------------


def entry(data: bytes, **extra) -> dict:
    return {
        "name": "thing",
        "version": "1",
        "url": "https://example.com/files/thing.bin",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        **extra,
    }


def no_network(url):
    raise AssertionError("the network was used")


def test_lock_file_pins_every_tool():
    lock = fetch_tools.load_lock()
    assert [tool["name"] for tool in lock["tools"]] == ["yt-dlp", "deno", "ffmpeg"]
    for tool in [*lock["tools"], lock["compiler"]]:
        assert tool["url"].startswith("https://github.com/")
        assert re.fullmatch(r"[0-9a-f]{64}", tool["sha256"])
        assert tool["size"] > 0
        assert "/latest/" not in tool["url"]
    ffmpeg = lock["tools"][2]
    assert re.search(r"/autobuild-\d{4}-\d\d-\d\d-\d\d-\d\d/", ffmpeg["url"])
    assert "lgpl-shared" in ffmpeg["url"]


def test_a_good_cached_file_is_used_again(tmp_path):
    (tmp_path / "thing.bin").write_bytes(b"good")
    path = fetch_tools.fetch(entry(b"good"), tmp_path, open_url=no_network)
    assert path.read_bytes() == b"good"


def test_a_damaged_cached_file_is_downloaded_again(tmp_path):
    (tmp_path / "thing.bin").write_bytes(b"evil")
    path = fetch_tools.fetch(entry(b"good"), tmp_path, open_url=lambda url: io.BytesIO(b"good"))
    assert path.read_bytes() == b"good"


@pytest.mark.parametrize("answer", [b"evil", b"good and more", b"go"])
def test_a_wrong_download_is_refused(tmp_path, answer):
    with pytest.raises(fetch_tools.ToolError):
        fetch_tools.fetch(entry(b"good"), tmp_path, open_url=lambda url: io.BytesIO(answer))
    assert list(tmp_path.iterdir()) == []


def make_zip(path, files):
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in files.items():
            archive.writestr(name, data)
    return path


def test_only_the_listed_files_are_unpacked(tmp_path):
    source = make_zip(tmp_path / "a.zip", {"x/bin/a.exe": "a", "x/bin/b.exe": "b", "../c": "c"})
    out = tmp_path / "out"
    fetch_tools.unpack({"name": "x", "folder": "x/bin/", "members": ["a.exe"]}, source, out)
    assert [path.name for path in out.iterdir()] == ["a.exe"]


def test_a_missing_member_is_an_error(tmp_path):
    source = make_zip(tmp_path / "a.zip", {"a.exe": "a"})
    with pytest.raises(fetch_tools.ToolError):
        fetch_tools.unpack({"name": "x", "members": ["b.exe"]}, source, tmp_path / "out")


# --- licences ------------------------------------------------------------------------------


def test_notices_name_every_shipped_package():
    text = notices.create()
    for name in ("httpx", "httpcore", "h11", "certifi", "keyring", "anyio", "idna", "socksio"):
        assert f"\n{name} " in text
    assert "pytest" not in {package.lower() for package in notices.shipped_packages()}


def test_notices_have_full_licence_texts_and_sources():
    text = notices.create()
    for part in (
        "GNU LESSER GENERAL PUBLIC LICENSE\n                       Version 3",
        "GNU GENERAL PUBLIC LICENSE\n                       Version 3",
        "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2",
        "This is free and unencumbered software released into the public domain",
        "the Deno authors",
        "https://download.qt.io/",
        "https://github.com/BtbN/FFmpeg-Builds",
        "97bfcd7fe3",
        "https://github.com/yt-dlp/yt-dlp",
    ):
        assert part in text, part


# --- program files -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "wanted"),
    [
        (r"PySide6\Qt6Core.dll", True),
        (r"PySide6\Qt6Svg.dll", True),
        (r"PySide6\plugins\platforms\qwindows.dll", True),
        (r"PySide6\plugins\imageformats\qsvg.dll", True),
        (r"PySide6\plugins\platforms\qminimal.dll", False),
        (r"PySide6\plugins\tls\qopensslbackend.dll", False),
        (r"PySide6\opengl32sw.dll", False),
        ("PySide6/Qt6Quick.dll", False),
        (r"PySide6\translations\qt_de.qm", False),
        ("libssl-3.dll", True),
        (r"tezload\ui\translations\hi.json", True),
    ],
)
def test_unneeded_qt_files_are_left_out(name, wanted, monkeypatch):
    monkeypatch.setattr(bundle_rules.sys, "platform", "win32")
    assert bundle_rules.wanted(name) is wanted


@pytest.mark.parametrize(
    ("name", "source", "wanted"),
    [
        ("PySide6/Qt/lib/libQt6Core.so.6", "/venv/x", True),
        ("PySide6/Qt/lib/libQt6DBus.so.6", "/venv/x", True),
        ("PySide6/Qt/plugins/platforms/libqxcb.so", "/venv/x", True),
        ("PySide6/Qt/plugins/platforms/libqvnc.so", "/venv/x", False),
        ("PySide6/Qt/plugins/platforminputcontexts/libibusplatforminputcontextplugin.so", "", True),
        ("PySide6/Qt/lib/libQt6Quick.so.6", "/venv/x", False),
        ("PySide6/Qt/translations/qt_de.qm", "/venv/x", False),
        ("libxcb-cursor.so.0", "/usr/lib/x86_64-linux-gnu/libxcb-cursor.so.0", False),
        ("tezload/ui/translations/hi.json", "/work/x", True),
    ],
)
def test_unneeded_files_are_left_out_on_linux(name, source, wanted, monkeypatch):
    monkeypatch.setattr(bundle_rules.sys, "platform", "linux")
    assert bundle_rules.wanted(name, source) is wanted


def test_a_tar_file_gives_only_the_listed_programs(tmp_path):
    source = tmp_path / "a.tar.xz"
    with tarfile.open(source, "w:xz") as archive:
        for name in ("x/bin/a", "x/bin/b", "../c"):
            entry = tarfile.TarInfo(name)
            entry.size = 1
            archive.addfile(entry, io.BytesIO(b"1"))
    out = tmp_path / "out"
    fetch_tools.unpack({"name": "x", "folder": "x/bin/", "members": ["a"]}, source, out)
    assert [path.name for path in out.iterdir()] == ["a"]
    with pytest.raises(fetch_tools.ToolError):
        fetch_tools.unpack({"name": "x", "folder": "x/bin/", "members": ["z"]}, source, out)


def test_both_systems_get_the_same_versions_of_the_tools():
    lock = fetch_tools.load_lock()
    versions = [{t["name"]: t["version"] for t in lock[k]} for k in ("tools", "linux_tools")]
    assert versions[0] == versions[1]


def test_version_numbers_for_windows():
    assert bundle_rules.version_tuple("0.1.0") == (0, 1, 0, 0)
    assert bundle_rules.version_tuple("1.2.3.4") == (1, 2, 3, 4)


def extension(folder: Path) -> Path:
    folder.mkdir()
    (folder / "manifest.json").write_text(
        json.dumps({"background": {"service_worker": "b.js"}, "icons": {"16": "icons/a.png"}})
    )
    (folder / "b.js").write_text("")
    (folder / "icons").mkdir()
    (folder / "icons" / "a.png").write_bytes(b"")
    return folder


def test_the_extension_copy_has_no_private_or_test_files(tmp_path):
    source = extension(tmp_path / "source")
    (source / "key.pem").write_text("secret")
    (source / "notes.md").write_text("")
    (source / "node_modules").mkdir()
    (source / "node_modules" / "x.js").write_text("")
    build.copy_extension(source, tmp_path / "copy")
    files = {p.relative_to(tmp_path / "copy").as_posix() for p in (tmp_path / "copy").rglob("*.*")}
    assert files == {"manifest.json", "b.js", "icons/a.png"}


def test_new_extension_files_are_copied_without_a_list(tmp_path):
    source = extension(tmp_path / "source")
    for name in ("new.js", "_locales/hi/messages.json"):
        (source / name).parent.mkdir(parents=True, exist_ok=True)
        (source / name).write_text("{}")
    beside = tmp_path / "other work"
    beside.mkdir()
    build.copy_extension(source, tmp_path / "copy")
    assert (tmp_path / "copy" / "new.js").is_file()
    assert (tmp_path / "copy" / "_locales" / "hi" / "messages.json").is_file()
    assert beside.is_dir()


def test_an_extension_with_a_missing_file_is_refused(tmp_path):
    source = extension(tmp_path / "source")
    (source / "b.js").unlink()
    with pytest.raises(build.BuildError, match="b.js"):
        build.copy_extension(source, tmp_path / "copy")


def test_private_keys_stop_the_build(tmp_path):
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "cacert.pem").write_text("-----BEGIN CERTIFICATE-----")
    build.refuse_private_files(tmp_path)
    (tmp_path / "sub" / "extension.txt").write_text("-----BEGIN PRIVATE KEY-----")
    with pytest.raises(build.BuildError, match="extension.txt"):
        build.refuse_private_files(tmp_path)


# --- installer -----------------------------------------------------------------------------


def section(name: str) -> str:
    match = re.search(rf"^\[{name}\]\n(.*?)(?=^\[|\Z)", SCRIPT, re.S | re.M)
    return match[1] if match else ""


def test_installs_for_one_user_under_a_fixed_id():
    setup = section("Setup")
    assert "PrivilegesRequired=lowest" in setup
    assert "PrivilegesRequiredOverridesAllowed" not in setup
    # A different ID would install a second copy instead of an upgrade. Never change it.
    assert '#define Id "{7C0B6E52-3B0B-4C39-9E5A-6D1F8A54B7E1}"' in SCRIPT
    assert r"{localappdata}\Programs\TezLoad" in SCRIPT


def test_installer_registers_the_same_browsers_as_the_app():
    found = re.findall(r'^#expr AddBrowser\("([^"]+)"\)', SCRIPT, re.M)
    assert found == list(registration.BROWSERS.values())


@only_windows
def test_installer_writes_the_same_host_manifest_as_the_app(tmp_path):
    host = tmp_path / "TezLoad" / "tezload-host.exe"
    host.parent.mkdir()
    host.write_bytes(b"")
    root = rf"Software\TezLoadTest\{uuid.uuid4()}"
    try:
        registration.register(host, tmp_path, root=root)
        expected = json.loads((tmp_path / f"{HOST_NAME}.json").read_text("utf-8"))
    finally:
        registration.unregister(root=root)
        remove_key(root)
    # The installer does the same replacement in helpers.iss.
    text = build.host_manifest().replace("@HOST@", str(host).replace("\\", "\\\\"))
    assert json.loads(text) == expected
    assert EXTENSION_ID in text


def remove_key(path):
    import winreg

    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as key:
        names = [winreg.EnumKey(key, i) for i in range(winreg.QueryInfoKey(key)[0])]
    for name in names:
        remove_key(rf"{path}\{name}")
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)


def test_uninstall_removes_the_startup_entry_and_never_whole_user_folders():
    assert re.search(r'ValueName: "TezLoad".*uninsdeletevalue', section("Registry"))
    deleted = [line for line in section("UninstallDelete").splitlines() if line.startswith("Type")]
    folders = [r"{#DataDir}\tools", r"{#DataDir}\media-temp"]
    assert deleted == [f'Type: filesandordirs; Name: "{folder}"' for folder in folders]
    trees = re.findall(r"DelTree\((.*?),", SCRIPT + HELPERS)
    assert trees == [r"ExpandConstant('{#DataDir}\logs')"]
    assert "Downloads" not in SCRIPT + HELPERS


def test_an_upgrade_keeps_the_tools_that_the_user_updated():
    """Those are in folders such as tools/deno-0123456789ab, named in tools/active.json."""
    removed = [line for line in section("InstallDelete").splitlines() if "DataDir" in line]
    assert removed == [
        r'Type: files; Name: "{#DataDir}\tools\av*.dll"',
        r'Type: files; Name: "{#DataDir}\tools\sw*.dll"',
    ]
    tools = fetch_tools.load_lock()["tools"]
    assert "active.json" not in {name for tool in tools for name in tool.get("members", [])}


def test_test_mode_changes_every_real_place():
    test, normal = re.search(r"#ifdef TestRoot\n(.*?)#else\n(.*?)#endif", SCRIPT, re.S).groups()
    names = re.compile(r"#define (\w+)")
    assert names.findall(normal) == names.findall(test)
    for real in ("{localappdata}", "{autoprograms}", "{autodesktop}"):
        assert real not in test
        assert real not in SCRIPT.replace(normal, "")


def test_the_licence_and_the_author_are_shown_and_installed():
    assert (ROOT / "LICENSE").read_text("utf-8").startswith(f"Required Notice: {COPYRIGHT}")
    script = (ROOT / "packaging" / "tezload.iss").read_text("utf-8")
    assert "LicenseFile=..\\LICENSE" in script
    assert 'Source: "..\\LICENSE"; DestDir: "{app}"' in script


def test_compiler_gets_names_and_version_from_the_app():
    command = build.compiler_command(Path("ISCC.exe"), test_root=None)
    assert f"/DAppVersion={APP_VERSION}" in command
    assert f"/DAuthor={AUTHOR}" in command
    assert AUTHOR in (ROOT / "pyproject.toml").read_text("utf-8")
    assert f"/DHostName={HOST_NAME}" in command
    assert not any("TestRoot" in part for part in command)
    command = build.compiler_command(Path("ISCC.exe"), test_root=Path("C:/x"))
    assert any(part.startswith("/DTestRoot=") for part in command)
