# Download manager

`DownloadManager` in `tezload/core/manager.py` owns all downloads. It decides what may happen, starts and stops the tasks, and tells everybody about changes. It does not
know how bytes are loaded.

**Why is it needed?** Without one owner, two clicks could start the same download twice, and a status could be "paused" while bytes still arrive.

## What it holds

```
  DownloadManager
     |-- items          number --> Download           the whole list
     |-- _jobs          number --> asyncio.Task       what runs now
     |-- _contexts      number --> RequestContext     cookies and logins, only in memory
     |-- _buckets       number --> TokenBucket        speed limit of one download
     |-- limit          TokenBucket                   speed limit of all
     |-- _locks         number --> Lock               one command at a time
     |-- held           numbers that wait for the user's answer
     `-- store          DownloadStore                 the database
```

## The states

```
                 start                size known            videos only
   +--------+ ---------> +---------+ ---------> +-------------+ ------> +---------+
   | queued |            | probing |            | downloading |         | merging |
   +--------+            +---------+            +-------------+         +---------+
     ^  ^  |                  |                    |     |                |     |
     |  |  | pause            | pause, error       |     | all bytes      |     |
     |  |  v                  v                    v     v                |     v
     |  | +--------+    from each of these:   paused,  +-----------+ <----+   paused,
     |  +-| paused |    paused or failed      failed   | completed |          failed
     |    +--------+                                   +-----------+
     |        |                                              |
     |        v                                              |
     |    +--------+                                         |
     +----| failed |                 "download again"        |
     |    +--------+                                         |
     +-------------------------------------------------------+
```

**In the source:** `_NEXT` in `tezload/core/models.py`.

The table behind the drawing:

| From | Allowed next states |
|---|---|
| queued | probing, paused, failed |
| probing | downloading, queued, paused, failed |
| downloading | merging, completed, queued, paused, failed |
| merging | completed, queued, paused, failed |
| paused | queued, failed |
| failed | queued |
| completed | queued ("download again") |

| State | Meaning |
|---|---|
| queued | Waits for its queue, or has just been started |
| probing | Asks the server for size and name |
| downloading | Bytes arrive |
| merging | ffmpeg joins or converts a video |
| paused | Stopped by the user, by a queue, or by the end of the app |
| completed | The file has its final name |
| failed | Stopped with a reason. **Resume** tries again |

There is no state "cancelled": to cancel means to remove the download from the list. There is no state "resuming": a resumed download goes through queued and probing.

Every change goes through one function:

**In the source:** `DownloadManager._set_status` in `tezload/core/manager.py`.

It gets the download, the new state, and for failures a code and a text.

First the rule is checked, then the database is updated, then the UI is told. A forbidden change raises an error. That is good: a mistake in the program is found in a
test and not by a user with a strange list.

## Commands

| Command | What happens |
|---|---|
| `add` | Checks link and checksum, saves, tells the UI, starts or waits. `hold` keeps it waiting for the user's answer |
| `pause` | Cancels the task and waits for its end |
| `resume` | Starts, unless it is finished |
| `restart` | Stops, throws the bytes away, starts from zero |
| `remove` | Stops, deletes the unfinished file, and on request also the finished one |
| `refresh_link` | Checks a new link and continues with it |
| `set_speed_limit` | For one or for all, at once |

## Starting a task

**In the source:** `DownloadManager._run` in `tezload/core/manager.py`.

It prepares what the transfer needs, picks the right kind (HTTP, FTP or video), and waits for its end.

This is the only place where the errors of a transfer end:

1. `CancelledError`: somebody paused it.
2. `DownloadError`: a known problem with a text for the user.
3. Everything else is a mistake in the program. The user sees "Something went wrong". The log gets only the type of the error and the place in the code, because the text could contain
   the link.

## One command at a time

You click "Pause" and at once "Remove". Both commands arrive while the task is still stopping. Each download has its own lock, so the second command waits for the first. Different
downloads do not wait for each other.

## History, duplicates, priorities

- **History:** finished downloads stay in the list until you remove them.
- **Duplicates:** `Engine.check_duplicate` looks for the same link and the same file name. The user chooses: keep both, replace, continue, or skip.
- **Priority:** the order inside a queue. There are no levels such as "high" or "low": not implemented.

## Failures and limits

| Situation | Reaction |
|---|---|
| Command for a removed download | "This download is no longer in the list" |
| The database cannot be written | The transfer fails with an internal error; the app goes on |
| File in use while deleting | "The file is in use and could not be deleted". The entry stays |

All downloads are in memory. 5000 rows are no problem (measured in `tests/ui/test_model.py`); hundreds of thousands were NOT TESTED.

**Tests:** `tests/integration/test_http.py`, `test_engine_service.py`, `test_engine_edge.py`.
**Build it yourself:** [step 7 of the tutorial](../09-build-from-scratch/07-download-manager.md).

---
Previous: [Pause and resume](pause-resume.md) · [All documents](../README.md) · Next: [Queues and scheduler](queues-and-scheduler.md)
