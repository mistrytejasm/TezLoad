# PyInstaller recipe: TezLoad.exe and tezload-host.exe share one _internal folder.
# Start it with build.py, which also checks the result.
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

HERE = Path(SPECPATH)
ROOT = HERE.parent
sys.path[:0] = [str(ROOT), str(HERE)]

import bundle_rules  # noqa: E402

from tezload.branding import APP_NAME, APP_VERSION, AUTHOR, COPYRIGHT  # noqa: E402

ICON = str(ROOT / "tezload" / "ui" / "icons" / "tezload.ico")
UI = ROOT / "tezload" / "ui"


def version_info(file_name, description):
    numbers = bundle_rules.version_tuple(APP_VERSION)
    texts = {
        "CompanyName": AUTHOR,
        "FileDescription": description,
        "FileVersion": APP_VERSION,
        "InternalName": Path(file_name).stem,
        "LegalCopyright": COPYRIGHT,
        "OriginalFilename": file_name,
        "ProductName": APP_NAME,
        "ProductVersion": APP_VERSION,
    }
    table = StringTable("040904B0", [StringStruct(name, text) for name, text in texts.items()])
    return VSVersionInfo(
        ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
        kids=[StringFileInfo([table]), VarFileInfo([VarStruct("Translation", [0x409, 1200])])],
    )


# Many parts are imported only when they are needed, so all of them are named here.
modules = [
    name
    for name in collect_submodules("tezload", on_error="raise")
    if name not in bundle_rules.ONLY_FOR_DEVELOPERS
]

app = Analysis(
    [str(ROOT / "tezload" / "app.py")],
    pathex=[str(ROOT)],
    hiddenimports=[*modules, "keyring.backends.Windows"],
    datas=[
        (str(path), f"tezload/ui/{folder}")
        for folder in ("icons", "translations")
        for path in (UI / folder).glob("*.*")
    ],
    runtime_hooks=[str(HERE / "self_check.py")],
    excludes=bundle_rules.EXCLUDED_MODULES,
)
host = Analysis(
    [str(ROOT / "native_host" / "host.py")],
    pathex=[str(ROOT)],
    excludes=[*bundle_rules.EXCLUDED_MODULES, "PySide6", "shiboken6", "httpx", "keyring"],
)
app.binaries = [item for item in app.binaries if bundle_rules.wanted(item[0])]
app.datas = [item for item in app.datas if bundle_rules.wanted(item[0])]

app_exe = EXE(
    PYZ(app.pure),
    app.scripts,
    exclude_binaries=True,
    name="TezLoad",
    icon=ICON,
    version=version_info("TezLoad.exe", APP_NAME),
    console=False,
    upx=False,
)
# Browsers talk to the host over stdin and stdout, so it must be a console program. They start it
# without a window; "hide-early" also hides the window if something else starts it.
host_exe = EXE(
    PYZ(host.pure),
    host.scripts,
    exclude_binaries=True,
    name="tezload-host",
    icon=ICON,
    version=version_info("tezload-host.exe", f"{APP_NAME} browser connection"),
    console=True,
    hide_console="hide-early",
    upx=False,
)
COLLECT(app_exe, host_exe, app.binaries, app.datas, host.binaries, host.datas, name="TezLoad", upx=False)
