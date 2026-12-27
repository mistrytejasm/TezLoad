"""Runs inside the packaged app before the app. It does nothing unless build.py asks for a check:

    TezLoad.exe --self-check result.json

Then it loads every part of the app, writes the problems it found, and ends without a window.
"""

import sys


def _check() -> list[str]:
    import importlib
    import pkgutil
    import traceback

    problems = []

    def attempt(name, job):
        try:
            if job() is False:
                problems.append(f"{name}: not available")
        except BaseException:
            problems.append(f"{name}: {traceback.format_exc(limit=-3)}")

    import tezload

    names = [module.name for module in pkgutil.walk_packages(tezload.__path__, "tezload.")]
    needed = ["tezload.ui.application", "tezload.media.media_task", "tezload.media.tools"]
    needed += ["tezload.grabber.crawler", "tezload.ipc.pipe_server", "tezload.ipc.registration"]
    for name in sorted({*names, *needed}):
        attempt(name, lambda name=name: importlib.import_module(name))

    def database():
        import sqlite3

        sqlite3.connect(":memory:").execute("SELECT 1")

    def certificates():
        import ssl

        import certifi

        ssl.create_default_context(cafile=certifi.where())

    def passwords():
        import keyring

        if sys.platform != "win32":  # the PC that builds the app has no keyring
            import keyring.backends.SecretService
            import secretstorage

            return bool(keyring.backends.SecretService.Keyring and secretstorage)
        return "Windows" in type(keyring.get_keyring()).__module__

    def pictures():
        from PySide6.QtGui import QIcon, QImageReader
        from PySide6.QtWidgets import QApplication

        from tezload import config

        app = QApplication.instance() or QApplication(["TezLoad"])
        formats = {bytes(name).decode() for name in QImageReader.supportedImageFormats()}
        icon = QIcon(str(config.icon_path()))
        return app is not None and {"svg", "ico", "png"} <= formats and bool(icon.availableSizes())

    def texts():
        from tezload.ui import i18n

        i18n.tr("check")

    for job in (database, certificates, passwords, pictures, texts):
        attempt(job.__name__, job)
    return problems


if sys.argv[1:2] == ["--self-check"] and len(sys.argv) == 3:
    import json
    import os

    found = _check()
    with open(sys.argv[2], "w", encoding="utf-8") as file:
        json.dump(found, file)
    os._exit(1 if found else 0)
