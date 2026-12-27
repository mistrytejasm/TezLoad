"""Export and import of the download list as JSON. Cookies and passwords are never included."""

import json
from pathlib import Path

from tezload.branding import APP_NAME
from tezload.core.models import Download, Kind, MediaOptions, Status
from tezload.engine.net import split_login
from tezload.ipc.protocol import ProtocolError, check_url

VERSION = 1
MAX_SIZE = 50 * 1024 * 1024
_TEXTS = ("file_name", "save_dir", "checksum", "created_at", "completed_at")


def write_list(path: Path, items: list[Download], categories: dict, queues: dict) -> int:
    rows = []
    for item in items:
        row = {name: getattr(item, name) for name in _TEXTS}
        row |= {
            "url": split_login(item.url)[0],
            "kind": item.kind,
            "completed": item.status is Status.COMPLETED,
            "total_bytes": item.total_bytes,
            "category": categories.get(item.category_id),
            "queue": queues.get(item.queue_id),
            "media_options": item.media_options,
        }
        rows.append(row)
    text = json.dumps({"app": APP_NAME, "version": VERSION, "downloads": rows}, indent=1)
    path.write_text(text, encoding="utf-8")
    return len(rows)


def read_list(path: Path) -> list[tuple[Download, str | None, str | None]]:
    """(download, category name, queue name) for each row. Raises ValueError with a clear text.
    The file may come from another person, so nothing in it is trusted."""
    try:
        if path.stat().st_size > MAX_SIZE:
            raise ValueError("The file is too large")
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data["downloads"]
        version = data["version"]
    except (KeyError, TypeError, UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise ValueError(f"This is not a {APP_NAME} list") from None
    if version != VERSION or not isinstance(rows, list):
        raise ValueError("This list was made by a different version of the app")
    return [_read_row(row) for row in rows]


def _read_row(row) -> tuple[Download, str | None, str | None]:
    broken = ValueError("The list is damaged")
    if not isinstance(row, dict):
        raise broken
    for name in (*_TEXTS, "category", "queue"):
        if row.get(name) is not None and not isinstance(row[name], str):
            raise broken
    try:
        url = split_login(check_url(row.get("url")))[0]
        kind = Kind(row.get("kind", Kind.HTTP))
    except (ProtocolError, ValueError):
        raise broken from None
    total = row.get("total_bytes")
    if total is not None and (type(total) is not int or total < 0):
        raise broken
    item = Download(url, row.get("file_name") or "", row.get("save_dir") or "", kind)
    item.checksum, item.created_at = row.get("checksum"), row.get("created_at") or ""
    if kind is Kind.MEDIA:
        options = row.get("media_options")
        if not isinstance(options, dict):
            raise broken
        item.media_options = MediaOptions.from_dict(options).to_dict()
    if row.get("completed") is True:
        item.status, item.completed_at = Status.COMPLETED, row.get("completed_at")
        item.total_bytes = item.done_bytes = total or 0
    return item, row.get("category"), row.get("queue")
