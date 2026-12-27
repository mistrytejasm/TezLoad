# Functions

The most important functions in detail. The path shows where to find each one. All others are listed in [Modules](modules.md).

**Words:** a *side effect* is everything a function does besides returning a value, such as writing a file.

## Where they work in one download

```
  check_url --> split_login --> clean_name --> find_category
                                                    |
                                                    v
  Engine.add --> DownloadManager.add --> QueueRunner.fill
                                                    |
                                                    v
  probe_once --> reserve --> SegmentMap.next_work <--+
                                    |                | a free
                                    v                | connection
                             HttpSession.get --------+
                                    |
                                    v
  Transfer.save (every second) --> Transfer.finish --> move_to_final
```

## Links and names

### `check_url`

**File:** `tezload/ipc/protocol.py`

| | |
|---|---|
| **Purpose** | Accept only safe links |
| **Parameters** | `url`: anything, not only text |
| **Returns** | The same link |
| **Side effects** | None |
| **Errors** | `ProtocolError` with the code `unsupported_url` |
| **Called by** | `manager.checked_url`, the dialogs, the native host through `validate_request` |
| **Calls** | `urlsplit` |

**Example:** `check_url("https://example.com/a.zip")` returns the link; `check_url("file:///x")` raises

### `split_login`

**File:** `tezload/engine/net.py`

| | |
|---|---|
| **Purpose** | Take user name and password out of a link |
| **Parameters** | `url`: a checked link |
| **Returns** | Clean link, and `Credentials` or `None` |
| **Side effects** | None |
| **Errors** | `ValueError` for an impossible address |
| **Called by** | Manager, engine, `transfer_list`, `http_task` |
| **Calls** | `urlsplit` |

**Example:** `https://a:b@example.com/x` becomes `https://example.com/x` and the login a, b

### `clean_name`

**File:** `tezload/engine/files.py`

| | |
|---|---|
| **Purpose** | Make a harmless file name |
| **Parameters** | `name`: from a server or user; `longest`: limit |
| **Returns** | A name that is valid on Windows and Linux |
| **Side effects** | None |
| **Errors** | None: every input gives a name |
| **Called by** | Engine, browser requests, grabber, transfers |
| **Calls** | `split_name` |

**Example:** `clean_name("../../a.bat")` returns `a.bat`

### `find_category`

**File:** `tezload/core/categories.py`

| | |
|---|---|
| **Purpose** | Choose a category by ending, then by type |
| **Parameters** | Categories, file name, type from the server |
| **Returns** | `Category` or `None` |
| **Side effects** | None |
| **Errors** | None |
| **Called by** | `Engine.describe` |
| **Calls** | `mimetypes` |

## Manager and engine

### `Engine.add`

**File:** `tezload/core/engine.py`

| | |
|---|---|
| **Purpose** | Add one download |
| **Parameters** | The download; cookies and logins; start now or wait; what to do with a duplicate |
| **Returns** | Number of the download, or `None` if it was skipped |
| **Side effects** | New row, events, perhaps a running task |
| **Errors** | `DownloadError`: wrong link, wrong checksum, unknown queue |
| **Called by** | Window (through `Bridge.call`) |
| **Calls** | `check_duplicate`, `DownloadManager.add`, `QueueRunner.fill` |

### `DownloadManager.add`

**File:** `tezload/core/manager.py`

| | |
|---|---|
| **Purpose** | Store a download and perhaps start it |
| **Parameters** | `hold=True` waits for the user |
| **Returns** | Number; negative for private ones |
| **Side effects** | Database, event `DownloadAdded` |
| **Errors** | `DownloadError` |
| **Called by** | `Engine`, `BrowserRequests`, command line |
| **Calls** | `checked_url`, `DownloadStore.add`, `_start` |

### `DownloadManager.pause`

**File:** `tezload/core/manager.py`

| | |
|---|---|
| **Purpose** | Stop and keep the progress |
| **Parameters** | Number |
| **Returns** | Nothing, after the task has really ended |
| **Side effects** | Positions saved, status "paused" |
| **Errors** | `KeyError` for an unknown number; `Engine.pause` checks first |
| **Called by** | `Engine`, `QueueRunner.stop`, `close` |
| **Calls** | `_stop` |

### `DownloadManager.refresh_link`

**File:** `tezload/core/manager.py`

| | |
|---|---|
| **Purpose** | Continue with a new link |
| **Parameters** | Number, new link |
| **Returns** | Nothing |
| **Side effects** | New `url`, then the download starts |
| **Errors** | `FileChanged` if it is another file |
| **Called by** | `Engine.refresh_link`, command line |
| **Calls** | `probe_link` or `probe_ftp`, `check_same_file` |

### `QueueRunner.fill`

**File:** `tezload/core/queues.py`

| | |
|---|---|
| **Purpose** | Start as many as there are free places |
| **Parameters** | Number of the queue |
| **Returns** | Nothing |
| **Side effects** | Starts tasks; may end the queue |
| **Errors** | None |
| **Called by** | `start`, `job_ended`, and `Engine` after changes |
| **Calls** | `waiting`, `active`, `DownloadManager.start` |

### `last_action`

**File:** `tezload/core/scheduler.py`

| | |
|---|---|
| **Purpose** | Find the newest start or stop between two moments |
| **Parameters** | Schedule, from, until |
| **Returns** | `"start"`, `"stop"` or `None` |
| **Side effects** | None |
| **Errors** | None |
| **Called by** | `Scheduler.due` |
| **Calls** | `windows` |

**Example:** Last look 21:58, now 22:03, start at 22:00: the answer is `"start"`

## Loading

### `probe_once`

**File:** `tezload/engine/http_task.py`

| | |
|---|---|
| **Purpose** | Learn size, name and support for parts |
| **Parameters** | Session, link |
| **Returns** | `Probe` |
| **Side effects** | One small request |
| **Errors** | `Temporary`, `LinkRefused`, `DownloadError` |
| **Called by** | `probe` |
| **Calls** | `HttpSession.get`, `read_range` |

### `HttpSession.get`

**File:** `tezload/engine/net.py`

| | |
|---|---|
| **Purpose** | One request, safe with redirects |
| **Parameters** | Link, extra headers |
| **Returns** | A context manager that gives the open answer |
| **Side effects** | Learns cookies |
| **Errors** | Our three kinds of errors |
| **Called by** | `http_task`, grabber, updater |
| **Calls** | httpx, `check_status` |

**Example:** `async with session.get(url, Range="bytes=0-0") as reply:`

### `SegmentMap.next_work`

**File:** `tezload/engine/segments.py`

| | |
|---|---|
| **Purpose** | Give a free connection some work |
| **Parameters** | None |
| **Returns** | `Segment`, or `None` when nothing is left to do |
| **Side effects** | May split a segment |
| **Errors** | None |
| **Called by** | `HttpTransfer._worker` |
| **Calls** | - |

### `SegmentMap.accept`

**File:** `tezload/engine/segments.py`

| | |
|---|---|
| **Purpose** | Cut off bytes that belong to another part |
| **Parameters** | Segment, received bytes |
| **Returns** | The bytes that may be written |
| **Side effects** | None |
| **Errors** | None |
| **Called by** | `HttpTransfer._fetch`, `FtpTransfer._pump` |
| **Calls** | - |

### `Transfer.save`

**File:** `tezload/engine/transfer.py`

| | |
|---|---|
| **Purpose** | Save the progress in the safe order |
| **Parameters** | None |
| **Returns** | Nothing |
| **Side effects** | Flush, then database |
| **Errors** | `DownloadError` for a disk problem |
| **Called by** | `_housekeeping`, and when a transfer stops |
| **Calls** | `PartFile.sync`, `Store.save_progress` |

### `Transfer.finish`

**File:** `tezload/engine/transfer.py`

| | |
|---|---|
| **Purpose** | Check and give the final name |
| **Parameters** | None |
| **Returns** | Nothing |
| **Side effects** | Renames the file, status "completed" |
| **Errors** | `DownloadError` for size, checksum or disk |
| **Called by** | `HttpTransfer.run`, `FtpTransfer.run` |
| **Calls** | `file_hash`, `move_to_final` |

### `run_to_end`

**File:** `tezload/engine/transfer.py`

| | |
|---|---|
| **Purpose** | Finish a step although the task is cancelled |
| **Parameters** | A coroutine; what to do at a cancellation |
| **Returns** | The result |
| **Side effects** | Delays the cancellation |
| **Errors** | Raises `CancelledError` afterwards |
| **Called by** | Transfers, engine, updater, media |
| **Calls** | `asyncio.shield` |

## Files and database

### `reserve`

**File:** `tezload/engine/files.py`

| | |
|---|---|
| **Purpose** | Take a free name and create the part file |
| **Parameters** | Folder, wanted name, replace or not |
| **Returns** | Final name and path of the part file |
| **Side effects** | A new empty file |
| **Errors** | `DownloadError` |
| **Called by** | `Transfer.start_fresh`, `Engine._move_part` |
| **Calls** | `_choices` |

### `move_to_final`

**File:** `tezload/engine/files.py`

| | |
|---|---|
| **Purpose** | Rename without ever replacing by accident |
| **Parameters** | Part file, folder, name, replace or not |
| **Returns** | The final path |
| **Side effects** | Renames; may wait 5 seconds |
| **Errors** | `DownloadError` |
| **Called by** | `Transfer`, `MediaTransfer` |
| **Calls** | `_rename_new` |

### `open_database`

**File:** `tezload/storage/db.py`

| | |
|---|---|
| **Purpose** | Open the database and update its tables |
| **Parameters** | Path |
| **Returns** | Connection |
| **Side effects** | May create the file and change tables |
| **Errors** | `sqlite3.Error`; `RuntimeError` for a database of a newer version |
| **Called by** | `EngineService`, command line |
| **Calls** | `_migrate` |

### `DownloadStore.update`

**File:** `tezload/storage/repositories.py`

| | |
|---|---|
| **Purpose** | Write all fields of a download |
| **Parameters** | The download |
| **Returns** | Nothing |
| **Side effects** | One transaction; nothing for private ones |
| **Errors** | `sqlite3.Error` |
| **Called by** | Manager, transfers, engine |
| **Calls** | - |

## Videos, browser, window

### `probe_media`

**File:** `tezload/media/probe.py`

| | |
|---|---|
| **Purpose** | Ask what a page offers |
| **Parameters** | Page, cookies, proxy, longest playlist |
| **Returns** | `MediaInfo` |
| **Side effects** | Starts yt-dlp; deletes its private folder |
| **Errors** | `DownloadError` |
| **Called by** | `Engine.probe_media` |
| **Calls** | `_ask`, `media_info` |

### `validate_request`

**File:** `tezload/ipc/protocol.py`

| | |
|---|---|
| **Purpose** | Check a message of the extension |
| **Parameters** | The message |
| **Returns** | The same message, if it is an object with a valid `id`, the right version, a known type and good fields |
| **Side effects** | None |
| **Errors** | `ProtocolError` |
| **Called by** | Host, `PipeServer`, `BrowserRequests` |
| **Calls** | `check_url` |

### `EngineService.call`

**File:** `tezload/core/service.py`

| | |
|---|---|
| **Purpose** | Run a method of the engine on its thread |
| **Parameters** | Name from `core/api.py`, arguments |
| **Returns** | `Future` |
| **Side effects** | What the method does |
| **Errors** | `ValueError` for an unknown name; other errors are in the `Future` |
| **Called by** | `Bridge.call` |
| **Calls** | `run_coroutine_threadsafe` |

### `Bridge.call`

**File:** `tezload/ui/bridge.py`

| | |
|---|---|
| **Purpose** | Ask the engine from a window |
| **Parameters** | Name, arguments, `then`, `fail`, `owner` |
| **Returns** | `Future` |
| **Side effects** | `then` or `fail` runs later on the UI thread |
| **Errors** | None are raised here; they go to `fail` |
| **Called by** | Controller and dialogs |
| **Calls** | `EngineService.call` |

**Example:** `bridge.call("pause", 5, fail=show_error, owner=self)`

### `read_links`

**File:** `tezload/ui/patterns.py`

| | |
|---|---|
| **Purpose** | Find links in text and expand patterns |
| **Parameters** | Text, most links |
| **Returns** | `FoundLinks` |
| **Side effects** | None |
| **Errors** | None |
| **Called by** | `batch_dialog.py` |
| **Calls** | `expand`, `check_url` |

## In the extension

| Function | File | Purpose | Called by |
|---|---|---|---|
| `handle(item, name)` | `extension/lib/capture.js` | Pause, offer to the app, cancel or give back | Events of `chrome.downloads` |
| `recover()` | `extension/lib/capture.js` | Continue downloads that a stopped worker left paused | Start of the worker, alarm |
| `startProbe(...)` | `extension/lib/video.js` | Start a look-up or reuse one | Messages of `content.js` and the popup |
| `getFormats(tabId, token)` | `extension/lib/video.js` | One question "ready?" | The same |
| `rulesAllow(file, settings)` | `extension/lib/rules.js` | The user's rules | `capture.js` |
| `cookiesFor({...})` | `extension/lib/cookies.js` | Cookies for one link | `capture.js`, `video.js`, `background.js` |
| `update(key, fallback, change)` | `extension/lib/state.js` | Change a remembered value, one after the other | Everywhere |

---
Previous: [Modules](modules.md) · [All documents](../README.md) · Next: [Events and commands](events.md)
