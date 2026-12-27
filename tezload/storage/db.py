"""Opens the SQLite database and brings it up to date with numbered migrations."""

import sqlite3
import time
from pathlib import Path

# Never edit an old entry after release. Add a new one at the end instead.
# Use ";" only to end a statement.
MIGRATIONS = [
    """
    CREATE TABLE categories (
      id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
      extensions TEXT NOT NULL, folder TEXT NOT NULL
    );
    CREATE TABLE queues (
      id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL,
      max_active INTEGER NOT NULL DEFAULT 3, schedule TEXT, after_action TEXT
    );
    CREATE TABLE downloads (
      id INTEGER PRIMARY KEY,
      kind TEXT NOT NULL CHECK (kind IN ('http','ftp','media')),
      url TEXT NOT NULL,
      final_url TEXT,
      referrer TEXT,
      file_name TEXT NOT NULL,
      save_dir TEXT NOT NULL,
      temp_path TEXT,
      total_bytes INTEGER,
      done_bytes INTEGER NOT NULL DEFAULT 0,
      status TEXT NOT NULL CHECK (status IN
        ('queued','probing','downloading','paused','merging','completed','failed')),
      resumable INTEGER NOT NULL DEFAULT 0,
      etag TEXT,
      last_modified TEXT,
      category_id INTEGER REFERENCES categories(id),
      queue_id INTEGER REFERENCES queues(id),
      queue_order INTEGER,
      max_connections INTEGER NOT NULL DEFAULT 8,
      speed_limit INTEGER,
      media_options TEXT,
      checksum TEXT,
      error_code TEXT,
      error_text TEXT,
      created_at TEXT NOT NULL,
      completed_at TEXT
    );
    CREATE TABLE segments (
      download_id INTEGER NOT NULL REFERENCES downloads(id) ON DELETE CASCADE,
      seg_id INTEGER NOT NULL,
      start_byte INTEGER NOT NULL,
      end_byte INTEGER NOT NULL,
      position INTEGER NOT NULL,
      PRIMARY KEY (download_id, seg_id)
    );
    CREATE TABLE settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
    """
    ALTER TABLE downloads ADD COLUMN overwrite INTEGER NOT NULL DEFAULT 0;
    INSERT OR IGNORE INTO queues (id, name) VALUES (1, 'Main queue');
    UPDATE downloads SET queue_id = 1 WHERE queue_id IS NULL
    """,
]


def open_database(path: Path | str) -> sqlite3.Connection:
    """The connection must stay on the thread that opened it."""
    if str(path) != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, isolation_level=None, timeout=10)
    try:
        db.row_factory = sqlite3.Row
        _use_wal(db)
        # FULL, not NORMAL: after a power loss, NORMAL may bring back old positions that belong to
        # a part file that was deleted and replaced in the meantime.
        db.execute("PRAGMA synchronous = FULL")
        db.execute("PRAGMA foreign_keys = ON")
        _migrate(db)
    except BaseException:
        db.close()
        raise
    return db


def _use_wal(db: sqlite3.Connection) -> None:
    """SQLite's own timeout does not cover this switch when several programs do it at once."""
    until = time.monotonic() + 10
    while True:
        try:
            db.execute("PRAGMA journal_mode = WAL")
            return
        except sqlite3.OperationalError:
            if time.monotonic() > until:
                raise
            time.sleep(0.02)


def _migrate(db: sqlite3.Connection) -> None:
    if _version(db) == len(MIGRATIONS):
        return
    # Look again after taking the write lock: another process may have just done the work.
    db.execute("BEGIN IMMEDIATE")
    try:
        version = _version(db)
        if version > len(MIGRATIONS):
            raise RuntimeError("This database was made by a newer version of the app")
        for script in MIGRATIONS[version:]:
            for statement in script.split(";"):  # executescript would end the transaction
                db.execute(statement)
        db.execute(f"PRAGMA user_version = {len(MIGRATIONS)}")
    except BaseException:
        db.execute("ROLLBACK")
        raise
    db.execute("COMMIT")


def _version(db: sqlite3.Connection) -> int:
    return db.execute("PRAGMA user_version").fetchone()[0]
