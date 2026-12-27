# Database ER diagram

An **ER diagram** shows tables and how they belong together. `1---n` means: one row here belongs to many rows there.

```
 +--------------------+                                   +--------------------+
 | categories         |                                   | queues             |
 |--------------------|                                   |--------------------|
 | id              PK |                                   | id              PK |
 | name        unique |                                   | name        unique |
 | extensions    JSON |                                   | max_active         |
 | folder             |                                   | schedule      JSON |
 +---------+----------+                                   | after_action       |
           | 1                                            +---------+----------+
           |                                                        | 1
           |              +----------------------------+            |
           +------------n | downloads                  | n----------+
                          |----------------------------|
                          | id                      PK |
                          | kind, url, final_url       |
                          | referrer                   |
                          | file_name, save_dir        |
                          | temp_path                  |
                          | total_bytes, done_bytes    |
                          | status, resumable          |
                          | etag, last_modified        |
                          | category_id             FK |
                          | queue_id                FK |
                          | queue_order                |
                          | max_connections            |
                          | speed_limit                |
                          | media_options         JSON |
                          | checksum, overwrite        |
                          | error_code, error_text     |
                          | created_at, completed_at   |
                          +-------------+--------------+
                                        | 1
                                        |
                                        | n
 +--------------------+   +-------------+--------------+
 | settings           |   | segments                   |
 |--------------------|   |----------------------------|
 | key             PK |   | download_id        PK, FK  |
 | value         JSON |   | seg_id             PK      |
 +--------------------+   | start_byte, end_byte       |
                          | position                   |
                          +----------------------------+
```

**Explanation**

1. A download belongs to at most one category and one queue.
2. A download has 1 to many segments. When it is deleted, they go too.
3. `settings` stands alone: one row for each setting.
4. JSON is used for small lists that are never searched, such as the days of a schedule.

## The real definition

The tables are made by `MIGRATIONS` in `tezload/storage/db.py`:

**In the source:** `MIGRATIONS` in `tezload/storage/db.py`.

It is a list of SQL texts. The first entry makes the five tables of the drawing. The second adds the column `overwrite` and the main queue.

The second entry was added later. An existing database gets only this one; a new database gets both. Both ways lead to the same tables.

More: [Persistence](../03-core-components/persistence.md).

---
Previous: [Data flow diagrams](data-flow.md) · [All documents](../README.md) · Next: [Modules](../07-code-reference/modules.md)
