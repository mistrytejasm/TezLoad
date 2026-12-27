"""Which files go into the packaged app. Used by tezload.spec."""

import re
import sys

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

# Linux: the tray icon and the file dialog need DBus, and typing Hindi or Gujarati needs the input
# plugins, so those stay.
_UNWANTED_LINUX = re.compile(
    r"""
    PySide6/Qt/(
        translations/ | qml/
      | lib/libQt6(Qml|Quick|Pdf|VirtualKeyboard|Designer|Labs|Sql|Test)
      | plugins/(tls|networkinformation|generic|sqldrivers|qmltooling|egldeviceintegrations)/
      | plugins/platforminputcontexts/.*virtualkeyboard
      | plugins/platforms/libq(eglfs|linuxfb|minimal|vkkhrdisplay|vnc|minimalegl)
      | plugins/imageformats/(?!libq(svg|ico|jpeg)\.so)
    )
    """,
    re.X,
)

EXCLUDED_MODULES = ["tkinter", "unittest", "pydoc", "doctest", "test", "setuptools", "pip"]
ONLY_FOR_DEVELOPERS = {"tezload.cli", "tezload.ui.make_icons"}


def wanted(name: str, source: str = "") -> bool:
    if sys.platform == "win32":
        return _UNWANTED.match(name.replace("\\", "/")) is None
    # Libraries of the system come from the packages that the .deb file asks for, so they also get
    # their security updates.
    return _UNWANTED_LINUX.match(name) is None and not source.startswith(("/usr/lib/", "/lib/"))


def version_tuple(version: str) -> tuple[int, int, int, int]:
    parts = [int(part) for part in version.split(".")]
    return tuple((parts + [0, 0, 0])[:4])
