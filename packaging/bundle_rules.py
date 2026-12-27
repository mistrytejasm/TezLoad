"""Which files go into the packaged app. Used by tezload.spec."""

import re

# The app uses Qt widgets, SVG pictures and a local pipe. PyInstaller also adds these, but nothing
# in the app needs them. Qt's network access is never used, so its TLS plugins are not needed.
_UNWANTED = re.compile(
    r"""
    PySide6/(
        translations/
      | opengl32sw\.dll
      | (Qt6)?(Qml|Quick|Pdf|VirtualKeyboard|OpenGL|Designer|Labs|DBus|Sql|Test)
      | plugins/(tls|networkinformation|platforminputcontexts|generic|sqldrivers|qmltooling)/
      | plugins/platforms/(?!qwindows\.dll)
      | plugins/imageformats/(?!(qsvg|qico|qjpeg)\.dll)
    )
    """,
    re.X | re.I,
)

EXCLUDED_MODULES = ["tkinter", "unittest", "pydoc", "doctest", "test", "setuptools", "pip"]
ONLY_FOR_DEVELOPERS = {"tezload.cli", "tezload.ui.make_icons"}


def wanted(name: str) -> bool:
    return _UNWANTED.match(name.replace("\\", "/")) is None


def version_tuple(version: str) -> tuple[int, int, int, int]:
    parts = [int(part) for part in version.split(".")]
    return tuple((parts + [0, 0, 0])[:4])
