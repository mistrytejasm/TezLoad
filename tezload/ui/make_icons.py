"""Draws tezload.ico and the PNG icons from tezload.svg.

Run it after changing the SVG: python -m tezload.ui.make_icons
"""

import struct
import sys

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QGuiApplication, QPixmap

from tezload.ui import art

ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
PNG_SIZES = (16, 32, 48, 128)


def _png(picture: QPixmap) -> bytes:
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    picture.save(buffer, "PNG")
    return bytes(buffer.data())


def ico_bytes(images: dict[int, bytes]) -> bytes:
    """An .ico file is a small table followed by the pictures. PNG pictures are allowed."""
    head = struct.pack("<HHH", 0, 1, len(images))
    offset = len(head) + 16 * len(images)
    table, body = b"", b""
    for side, data in images.items():
        shown = side % 256  # 256 is written as 0
        table += struct.pack("<BBBBHHII", shown, shown, 0, 0, 1, 32, len(data), offset + len(body))
        body += data
    return head + table + body


def main() -> None:
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    images = {side: _png(art.logo(side)) for side in {*ICO_SIZES, *PNG_SIZES}}
    (art.ICONS / "tezload.ico").write_bytes(ico_bytes({s: images[s] for s in ICO_SIZES}))
    for side in PNG_SIZES:
        (art.ICONS / f"icon{side}.png").write_bytes(images[side])
    del app


if __name__ == "__main__":
    main()
