# Step 7: Download manager

## Objective

A list of downloads with a queue, pause, resume and remove.

## Concepts

- **Task:** a coroutine that runs on its own. `asyncio.create_task` starts it.
- **Cancelling:** a request to a task to stop at its next `await`.
- **Queue:** who waits is started when a place is free.

## Files

`minidl/manager.py`, `minidl/store.py` (a first version), `try_manager.py`

## Steps

**1.** The manager needs somebody who remembers the list. Begin with one who forgets everything:

A class `Store` with four methods:

| Method | For now |
|---|---|
| `add` | Gives the item the next number and keeps it in a dictionary |
| `save` | Does nothing |
| `remove` | Does nothing, so that no number is given twice |
| `all` | Returns an empty list |

This is a useful trick: first the **form** of a part (which methods?), later the real work.

**2.** The class `Manager`. It gets the store, a function `tell` for news, and the limit (2). It owns the dictionary `items`, the dictionary `jobs` with the running tasks, and one httpx client for all.

| Method | What it does |
|---|---|
| `snapshot` | Returns copies of all items |
| `add` | Check the link, make the item, store it, tell the window, `_fill` |
| `pause` | Running: cancel the task and wait for its end. Queued: only change the state |
| `resume` | Paused or failed: change to queued, `_fill` |
| `remove` | Pause, take it off the list and out of the store, delete the unfinished file, tell the window its number |
| `close` | Set the limit to 0, pause everything, close the client |
| `_fill` | Start waiting items as tasks until the limit is reached |
| `_run` | Run one `Download` and record how it ended |

```
  add --> queued --> _fill: fewer than 2 running? --> task --> _run
                       ^                                        |
                       +--------- finally: _fill --------------+
```

- **`_fill`** starts what fits. It is called whenever a place may have become free. Calling it too often does no harm.
- **`pause`** cancels the task and then **waits** for its end. Without `asyncio.wait`, a quick "resume" could start a second task that writes into the same file.
- **The strange case in `pause`:** a task that is cancelled before its first step never runs at all, not even its `finally`. Then `pause` must clean up itself. Our own first version forgot this, and
  the script below never ended.
- **`_run`** is the only place that decides how a download ends: no error means done, `CancelledError` means paused, `Failed` and `OSError` mean failed with a text, and any other error means "Something went wrong". In every case, the job leaves the dictionary, and `_fill` is called.
- **Copies:** `copy.deepcopy` makes a copy for the window. It never gets the original.
- In `__init__`, "running" becomes "paused": at the start of the program nothing can be running.

**3.** Try it with a server as in step 6:

Write `try_manager.py`: it adds the same link three times, pauses the first download at once, continues it, waits until no job is left, and closes the manager. Its `tell` prints number, name and state.

```bash
.venv/Scripts/python.exe try_manager.py http://127.0.0.1:8000/NAME-OF-YOUR-FILE
```

## Expected result

Lines with the states of three downloads. At most two are "running" at the same time. At the end there are three files, two of them with `(1)` and `(2)` in the name.

## Tests

`test_queue_limit_and_same_name`, `test_pause_and_resume` and `test_pause_before_the_start` in [step 11](11-testing.md).

## Common mistakes

- Believing that `finally` always runs. It does not, if the task had not begun.
- Catching `CancelledError` and doing nothing.
- `create_task` without keeping the task. Python may remove it while it runs.
- Writing the text of an unknown error into the log. It can hold the link.

## Check list

- [ ] You know what happens if you press "Pause" twice.
- [ ] A failed download does not stop the others.

**In TezLoad:** a lock for each download orders quick commands, and there are several queues with schedules: [Download manager](../03-core-components/download-manager.md).

---
Previous: [Step 6: Download engine](06-download-engine.md) · [All documents](../README.md) · Next: [Step 8: Persistence](08-persistence.md)
