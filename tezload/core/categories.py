"""Sorts downloads into categories by file extension, then by MIME type."""

import mimetypes
from collections.abc import Iterable
from pathlib import Path

from tezload.core.models import Category

DEFAULTS = [
    Category("Compressed", "zip rar 7z tar gz tgz bz2 xz zst iso cab".split(), "Compressed"),
    Category(
        "Documents",
        "pdf doc docx xls xlsx ppt pptx txt rtf odt ods odp epub csv md".split(),
        "Documents",
    ),
    Category("Music", "mp3 m4a aac flac wav ogg opus wma aiff".split(), "Music"),
    Category("Video", "mp4 mkv webm avi mov wmv flv m4v mpg mpeg ts 3gp".split(), "Video"),
    Category("Programs", "exe msi msix apk appx jar bat".split(), "Programs"),
]
_MIME_GROUPS = {"audio/": "mp3", "video/": "mp4"}


def clean_extensions(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(e for v in values if (e := v.strip().lower().lstrip("*.").strip())))


def find_category(
    categories: Iterable[Category], file_name: str, mime: str | None = None
) -> Category | None:
    categories = list(categories)

    def having(extension: str) -> Category | None:
        return next((c for c in categories if extension and extension in c.extensions), None)

    if found := having(Path(file_name).suffix.lower().lstrip(".")):
        return found
    mime = (mime or "").split(";")[0].strip().lower()
    if not mime:
        return None
    if found := having((mimetypes.guess_extension(mime) or "").lstrip(".")):
        return found
    for start, extension in _MIME_GROUPS.items():
        if mime.startswith(start):
            return having(extension)
    return None


def folder_of(category: Category | None, download_dir: str) -> str:
    """A category folder may be a full path or a name inside the download folder."""
    return str(Path(download_dir) / category.folder) if category else download_dir
