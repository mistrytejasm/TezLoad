"""Reads and writes downloads. Cookies and passwords never come here."""

import json
import sqlite3
from collections.abc import Iterable
from contextlib import contextmanager

from tezload.core.models import Download, ErrorCode, Kind, SegmentState, Status

_COLUMNS = (
    "kind url final_url referrer file_name save_dir temp_path total_bytes done_bytes status "
    "resumable etag last_modified category_id queue_id queue_order max_connections speed_limit "
    "media_options checksum overwrite error_code error_text created_at completed_at"
).split()


class DownloadStore:
    def __init__(self, db: sqlite3.Connection):
        self.db = db
        self._private = 0
        self._together = False

    @contextmanager
    def together(self):
        """Write several changes at once. Nothing else may run until this ends."""
        with self._transaction():
            self._together = True
            try:
                yield
            finally:
                self._together = False

    @contextmanager
    def _transaction(self):
        if self._together:
            yield
            return
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    def add(self, item: Download, private: bool = False) -> int:
        if private:  # lives in memory only, so nothing about it may reach the disk
            self._private -= 1
            item.id = self._private
            return item.id
        marks = ", ".join("?" * len(_COLUMNS))
        with self._transaction():
            cursor = self.db.execute(
                f"INSERT INTO downloads ({', '.join(_COLUMNS)}) VALUES ({marks})", _values(item)
            )
            item.id = cursor.lastrowid
            self._write_segments(item.id, item.segments)
        return item.id

    def update(self, item: Download) -> None:
        """Save every field and the segments together, so they always match."""
        if item.private:
            return
        sets = ", ".join(f"{name} = ?" for name in _COLUMNS)
        with self._transaction():
            self.db.execute(f"UPDATE downloads SET {sets} WHERE id = ?", (*_values(item), item.id))
            self._write_segments(item.id, item.segments)

    def save_progress(self, item_id: int, done: int, segments: Iterable[SegmentState]) -> None:
        """Call this only AFTER the file was flushed to disk."""
        if item_id < 0:
            return
        with self._transaction():
            self.db.execute("UPDATE downloads SET done_bytes = ? WHERE id = ?", (done, item_id))
            self._write_segments(item_id, segments)

    def get(self, item_id: int) -> Download | None:
        row = self.db.execute("SELECT * FROM downloads WHERE id = ?", (item_id,)).fetchone()
        return self._read(row) if row else None

    def all(self) -> list[Download]:
        return [self._read(row) for row in self.db.execute("SELECT * FROM downloads ORDER BY id")]

    def remove(self, item_id: int) -> None:
        self.db.execute("DELETE FROM downloads WHERE id = ?", (item_id,))

    def _write_segments(self, item_id: int, segments: Iterable[SegmentState]) -> None:
        self.db.execute("DELETE FROM segments WHERE download_id = ?", (item_id,))
        self.db.executemany(
            "INSERT INTO segments VALUES (?, ?, ?, ?, ?)",
            [(item_id, s.id, s.start, s.end, s.pos) for s in segments],
        )

    def _read(self, row: sqlite3.Row) -> Download:
        data = {name: row[name] for name in _COLUMNS}
        data["kind"] = Kind(data["kind"])
        data["status"] = Status(data["status"])
        data["resumable"] = bool(data["resumable"])
        data["overwrite"] = bool(data["overwrite"])
        data["error_code"] = ErrorCode(data["error_code"]) if data["error_code"] else None
        data["media_options"] = json.loads(data["media_options"]) if data["media_options"] else None
        found = self.db.execute(
            "SELECT seg_id, start_byte, end_byte, position FROM segments "
            "WHERE download_id = ? ORDER BY seg_id",
            (row["id"],),
        )
        return Download(id=row["id"], segments=[SegmentState(*s) for s in found], **data)


def _values(item: Download) -> list:
    values = [getattr(item, name) for name in _COLUMNS]
    options = _COLUMNS.index("media_options")
    values[options] = json.dumps(item.media_options) if item.media_options is not None else None
    return values
