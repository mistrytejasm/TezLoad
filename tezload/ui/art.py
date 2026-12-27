"""Our own icons, drawn as SVG lines on a 24 x 24 grid and coloured to fit the theme."""

import functools

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from tezload import config

ICONS = config.icon_path().parent

_LINES = {
    "add": "M12 5v14M5 12h14",
    "video": "M4 6.5h11a1.5 1.5 0 0 1 1.5 1.5v8a1.5 1.5 0 0 1-1.5 1.5H4zM16.5 10.5l4-2.5v8l-4-2.5",
    "batch": "M4 6h11M4 12h7M4 18h7M17 11v8M13 15h8",
    "globe": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17M3.5 12h17"
    "M12 3.5c-4.5 4.8-4.5 12.2 0 17M12 3.5c4.5 4.8 4.5 12.2 0 17",
    "play": "M8 5.5l10 6.5l-10 6.5z",
    "pause": "M8.5 5.5v13M15.5 5.5v13",
    "play_all": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17M10 8.5l5.5 3.5l-5.5 3.5z",
    "pause_all": "M12 3.5a8.5 8.5 0 1 0 0 17a8.5 8.5 0 1 0 0-17M10 9v6M14 9v6",
    "restart": "M5 12a7 7 0 1 0 2.4-5.3M7.8 3v4h-4",
    "trash": "M5 7h14M9.5 7V4.5h5V7M7 7l.8 12.5h8.4L17 7M10.5 10.5v5.5M13.5 10.5v5.5",
    "folder": "M3.5 18.5v-12h6l2 2.5h9v9.5z",
    "file": "M6.5 3.5h7l4 4v13h-11zM13.5 3.5v4h4",
    "open": "M13 5h6v6M19 5l-8.5 8.5M10 6H5v13h13v-5",
    "queue": "M4 6h16M4 12h16M4 18h10M17.5 16v4l3-2z",
    "settings": "M4 7h8M17 7h3M14.5 4.5v5M4 17h3M12 17h8M9.5 14.5v5",
    "search": "M10.5 4.5a6 6 0 1 0 0 12a6 6 0 1 0 0-12M15 15l5 5",
    "link": "M10 14l4-4M8.5 11l-3 3a3.2 3.2 0 0 0 4.5 4.5l3-3"
    "M15.5 13l3-3a3.2 3.2 0 0 0-4.5-4.5l-3 3",
    "clock": "M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0-16M12 8v4.5l3 2",
    "check": "M5 12.5l4.5 4.5L19 7.5",
    "warning": "M12 4.5L3.5 19h17zM12 10v4M12 16.6v.1",
    "info": "M12 4a8 8 0 1 0 0 16a8 8 0 1 0 0-16M12 11v5M12 8v.1",
    "close": "M6.5 6.5l11 11M17.5 6.5l-11 11",
    "music": "M9 17.5V6l10-2v11.5M9 17.5a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0"
    "M19 15.5a2.5 2.5 0 1 1-5 0a2.5 2.5 0 1 1 5 0",
    "archive": "M4 4.5h16v4.5H4zM5.5 9v10.5h13V9M10 12.5h4",
    "document": "M6.5 3.5h7l4 4v13h-11zM13.5 3.5v4h4M9 12h6M9 15.5h6",
    "program": "M4 5h16v14H4zM4 9h16M8 12.5l2 2l-2 2M12.5 16.5h3.5",
    "all": "M4.5 4.5h6v6h-6zM13.5 4.5h6v6h-6zM4.5 13.5h6v6h-6zM13.5 13.5h6v6h-6z",
    "tag": "M4 4.5h7.5l8.5 8.5l-7 7L4 11.5zM8 8.4v.1",
    "download": "M12 4v10M7.5 10l4.5 4.5l4.5-4.5M5 19.5h14",
    "up": "M12 19V5M6.5 10.5L12 5l5.5 5.5",
    "down": "M12 5v14M6.5 13.5L12 19l5.5-5.5",
    "browser": "M10 4.5a2 2 0 1 1 4 0V6h4.5v4.5H17a2 2 0 1 0 0 4h1.5V19.5h-13V14.5H7"
    "a2 2 0 1 0 0-4H5.5V6H10z",
    "speed": "M4 17a8.5 8.5 0 1 1 16 0M12 15l4-5.5",
    "menu": "M4 7h16M4 12h16M4 17h16",
    "copy": "M8.5 8.5h11v11h-11zM5 15.5H4.5v-11h11V5",
}
NAMES = frozenset(_LINES)
_FILLED = {"play"}


def _svg(name: str, color: str) -> QByteArray:
    fill = color if name in _FILLED else "none"
    return QByteArray(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{_LINES[name]}" '
        f'fill="{fill}" stroke="{color}" stroke-width="1.7" stroke-linecap="round" '
        f'stroke-linejoin="round"/></svg>'.encode()
    )


def _draw(source: QByteArray, side: int) -> QPixmap:
    picture = QPixmap(side, side)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(source).render(painter, QRectF(0, 0, side, side))
    painter.end()
    return picture


@functools.lru_cache(maxsize=512)
def icon(name: str, color: str, disabled: str = "") -> QIcon:
    """Drawn at every size that 100% to 200% scaling needs, so it stays sharp."""
    result = QIcon()
    for side in (16, 20, 24, 28, 32, 36, 40, 48, 64):
        result.addPixmap(_draw(_svg(name, color), side))
        if disabled:
            result.addPixmap(_draw(_svg(name, disabled), side), QIcon.Mode.Disabled)
    return result


@functools.lru_cache(maxsize=1)
def app_icon() -> QIcon:
    result = QIcon(str(ICONS / "tezload.ico"))
    for side in (128, 256):
        result.addPixmap(logo(side))
    return result


@functools.lru_cache(maxsize=16)
def logo(side: int) -> QPixmap:
    """The app icon at any size, straight from the SVG."""
    picture = QPixmap(side, side)
    picture.fill(Qt.GlobalColor.transparent)
    painter = QPainter(picture)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    QSvgRenderer(str(ICONS / "tezload.svg")).render(painter, QRectF(0, 0, side, side))
    painter.end()
    return picture


_KINDS = {
    "archive": "zip rar 7z tar gz bz2 xz tgz iso cab",
    "music": "mp3 m4a flac wav ogg opus aac wma",
    "video": "mp4 mkv webm avi mov wmv flv m4v mpg mpeg ts 3gp",
    "document": "pdf doc docx xls xlsx ppt pptx txt epub odt csv rtf md",
    "program": "exe msi apk msix bat cmd appx jar",
}
KIND_OF = {ext: kind for kind, names in _KINDS.items() for ext in names.split()}


def kind_icon(extension: str) -> str:
    return KIND_OF.get(extension, "file")
