# Persistence

**Persistence** means that data survives the end of the program. TezLoad uses SQLite: a complete database in one file, `tezload.db`, without a server. It is part of Python.

**Why not a JSON file?** It must be written again as a whole for every change. A crash in the middle destroys it. SQLite changes only what is needed, and a change is either complete or did not
happen.

## Tables

```
  +--------------+         +---------------------------+         +--------------+
  | categories   |         | downloads                 |         | queues       |
  |--------------|         |---------------------------|         |--------------|
  | id        PK |1-------n| id                     PK |n-------1| id        PK |
  | name  unique |         | category_id            FK |         | name  unique |
  | extensions   |         | queue_id, queue_order  FK |         | max_active   |
  | folder       |         | kind, url, final_url      |         | schedule     |
  +--------------+         | file_name, save_dir       |         | after_action |
                           | temp_path                 |         +--------------+
  +--------------+         | total_bytes, done_bytes   |
  | settings     |         | status, resumable         |         +-------------------+
  |--------------|         | etag, last_modified       |         | segments          |
  | key       PK |         | checksum, overwrite       |         |-------------------|
  | value        |         | error_code, error_text    |1-------n| download_id  PK FK|
  +--------------+         | created_at, completed_at  |         | seg_id       PK   |
                           | ...                       |         | start_byte        |
                           +---------------------------+         | end_byte, position|
                                                                 +-------------------+
```

PK is the primary key (the unique number of a row), FK a foreign key (it points to a row of another table). All columns are in the
[ER diagram](../06-diagrams/database-er-diagram.md). There are no extra indexes: the whole list is read once at the start, and later changes use the primary key.

## Opening

**In the source:** `open_database` in `tezload/storage/db.py`.

It opens the file, sets the options below, and runs missing migrations. If anything fails, the connection is closed again.

- **WAL** (write-ahead log): changes first go to a second file, `tezload.db-wal`. Another process, such as `tezload.cli list`, can read at the same time.
- **synchronous = FULL**: every change waits until the disk has it. The weaker setting could bring back old positions after a power cut, although the part file is already a new one.
- **foreign_keys = ON**: when a download is deleted, its segments go too (`ON DELETE CASCADE`).

## Changing the tables later

**In the source:** `_migrate` in `tezload/storage/db.py`.

It compares the stored number with the number of known migrations. If some are missing, it takes the write lock, **looks again** (another process may have been faster), runs the missing ones and stores the new number.

A **migration** is a numbered change of the tables. The database stores in `user_version` how many have run. An old database gets only the missing ones, inside one transaction: all or nothing. A
database from a newer TezLoad is refused, because an old program could damage it. **Rule:** never change an old entry of `MIGRATIONS`, only add a new one.

## Reading and writing

`DownloadStore` turns rows into `Download` objects and back:

**In the source:** `DownloadStore.update` in `tezload/storage/repositories.py`.

It saves all fields and the segments in one transaction, so they always fit together. Private downloads are skipped.

The `?` are important: values are never glued into the SQL text, so a file name such as `'); DROP TABLE` stays a harmless name. The column names in the text come from a fixed list in the
code.

| Operation | Method | When |
|---|---|---|
| Create | `add` | A new download |
| Read | `all` | Once, at the start |
| Update | `update`, `save_progress` | Every change of status; every second for the positions |
| Delete | `remove` | "Remove" |
| Many at once | `together` | 1000 links: groups of 100 in one transaction |

## What is not in the database

| Data | Where it is |
|---|---|
| Passwords | Windows Credential Manager, or the keyring on Ubuntu (`storage/logins.py`) |
| Cookies | Only in memory |
| Downloads of private windows | Only in memory, with negative numbers |

Links **are** in the database as normal text, and a link can hold a secret key. On Ubuntu only the owner can read the folder.

## Other files

| File in the data folder | What it is |
|---|---|
| `engine.lock` | Makes sure that only one engine runs |
| `logs/host.log` | One line for each browser message: time, type, result |
| `media-temp/` | Cookie files for yt-dlp, deleted after use |
| `tools/`, `tools/active.json` | Video tools, and which version is used |

## Failures

| Situation | Reaction |
|---|---|
| Crash in the middle of a write | SQLite undoes the half change at the next start |
| Two programs open the database at once | They wait up to 10 seconds for each other |
| Database damaged or from a newer version | TezLoad shows a message and does not start. There is no automatic repair or backup |

**Tests:** `test_old_database_is_upgraded` and others in `tests/integration`. **Build it yourself:** [step 8](../09-build-from-scratch/08-persistence.md).

---
Previous: [File management](file-management.md) · [All documents](../README.md) · Next: [Progress tracking](progress-tracking.md)
