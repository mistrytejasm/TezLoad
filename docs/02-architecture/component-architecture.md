# Component architecture

The main parts, each with the same questions: what, why, how, where, what goes in and out, what happens when it fails, and how
you would build or improve it.

```
             App (application.py)
              |            |
        MainWindow       PipeServer <--- tezload-host <--- extension
              |            |
         Controller        |
              |            |
            Bridge ------- + ------> EngineService            UI thread
  ==================================|===================================
                                    v                          engine thread
                                  Engine
           +-----------+-------+----+-----+-------------+
           v           v       v          v             v
      QueueRunner  Scheduler  BrowserRequests  Grabber  DownloadManager
           |                                             |        |
           +-------------------------------------------->+        v
                                                         |   DownloadStore --> SQLite
                                  +----------------------+
                                  v           v          v
                            HttpTransfer  FtpTransfer  MediaTransfer
                                  |           |          |
                              HttpSession  ftplib    yt-dlp, ffmpeg
```

## EngineService

| Question | Answer |
|---|---|
| What is it? | A thread with an asyncio loop, and the engine inside |
| Why? | The window must never wait for the network |
| Where? | `tezload/core/service.py`. Uses only the standard library |
| Gets | The name of a call and its arguments; messages from the browser |
| Gives | A `Future`, and events through the function `emit` |
| Called by, calls | `Bridge`, `PipeServer`; calls `Engine` |
| When it fails | `start()` raises the reason on the calling thread. A call after the end gives a failed `Future` |
| Limits | One engine for one data folder |
| To improve | Report how long calls take |

**In the source:** `EngineService.call` in `tezload/core/service.py`.

It takes the name of a call and its values, checks the name against the list of allowed calls, and hands the work to the engine thread. The caller gets a `Future` at once.

`_NAMES` holds the names of `core/api.py`. So a typing error is found at once, and the UI cannot reach inner methods. **To build it:** start a
thread, run `asyncio.run` in it, and send work with `asyncio.run_coroutine_threadsafe`.

## Engine

| Question | Answer |
|---|---|
| What is it? | The object that carries out every wish of the user |
| Why? | One place where rules are checked: names, folders, limits, duplicates |
| Where? | `tezload/core/engine.py` |
| Gets | Calls from the UI, messages from the extension |
| Gives | Results as copies, and events |
| Called by, calls | `EngineService`; calls the manager, queues, stores, media, grabber |
| When it fails | Raises `DownloadError` with a readable text |
| Limits | With about 750 lines it is the largest class. See the [review](../11-improvements/technical-review.md) |
| To improve | Move the parts for lists and videos into their own classes |

**To build it:** begin with a manager only. Add such a class when several parts need the same rules.

## DownloadManager

| Question | Answer |
|---|---|
| What is it? | The owner of all downloads and of their running tasks |
| Why? | Exactly one place may change a status |
| Where? | `tezload/core/manager.py` |
| Gets | A `Download`, and commands: pause, resume, restart, remove |
| Gives | Status changes to the database and to the UI |
| Called by, calls | `Engine`, `QueueRunner`, the command line; calls the transfers and `DownloadStore` |
| When it fails | A failed transfer becomes the status "failed" with a code and a text |
| Limits | All downloads are in memory; the list is not loaded in pages |
| To improve | Keep finished downloads only in the database |

Details: [Download manager](../03-core-components/download-manager.md).

## Transfers: HTTP, FTP and media

| Question | Answer |
|---|---|
| What are they? | One object for one running download |
| Why three? | The way to get the bytes differs; the manager only calls `run()` |
| Where? | `engine/http_task.py`, `engine/ftp_task.py`, `media/media_task.py`. The first two share `engine/transfer.py` |
| Gets | A `Download` and an `Env`: settings, store, events, speed limits, cookies |
| Gives | A finished file, progress events |
| Called by, calls | `DownloadManager._run`; calls the network, files, or yt-dlp |
| When it fails | Raises `DownloadError`. What was saved stays |
| Limits | FTP has one connection; video parts are not forced to the disk |
| To improve | Write to the disk in a helper thread |

Details: [Download engine](../03-core-components/download-engine.md), [Video download](../03-core-components/video-download.md).

## Queues and scheduler

| Question | Answer |
|---|---|
| What are they? | Rules about when a waiting download starts |
| Why? | Twenty downloads at once are slower than three after each other |
| Where? | `core/queues.py`, `core/scheduler.py` |
| Gets | Ended downloads, start and stop times |
| Gives | Starts of downloads, "this queue is finished" |
| Called by, calls | `Engine`; calls `DownloadManager` |
| When it fails | One broken schedule is logged, the others go on |
| Limits | TezLoad must be running; it does not wake the PC |

Details: [Queues and scheduler](../03-core-components/queues-and-scheduler.md).

## Storage

| Question | Answer |
|---|---|
| What is it? | Small classes that read and write one kind of data |
| Why? | No SQL anywhere else |
| Where? | `storage/db.py`, `repositories.py`, `organising.py`, `logins.py` |
| Gets, gives | Model objects |
| Called by | `DownloadManager`, `Engine`, transfers (positions) |
| When it fails | A failed write is undone as a whole. A database from a newer version is refused |
| Limits | Links are stored as normal text |

Details: [Persistence](../03-core-components/persistence.md).

## Browser connection

| Question | Answer |
|---|---|
| What is it? | Extension, native host, pipe, `BrowserRequests` |
| Why four parts? | Each runs in another program, with other rights |
| Where? | `extension/`, `native_host/host.py`, `ipc/`, `core/browser.py` |
| Gets | Downloads, links and videos that the user wants |
| Gives | "accepted", lists of qualities, or an error code |
| When it fails | The browser downloads the file itself |
| Limits | No Firefox. Snap and Flatpak browsers cannot connect |

Details: [Browser integration](../03-core-components/browser-integration.md).

## User interface

| Question | Answer |
|---|---|
| What is it? | Windows that show copies of the data, and send wishes |
| Why the split into bridge, controller, model and windows? | Each can be tested alone |
| Where? | `tezload/ui` |
| Gets | Events and snapshots |
| Gives | Calls such as `add`, `pause` |
| When it fails | A readable text in the window, never a link or a technical message |
| Limits | Window size and column widths are not remembered |

Details: [User interface](../03-core-components/user-interface.md).

---
Previous: [Application lifecycle](application-lifecycle.md) · [All documents](../README.md) · Next: [Architecture decisions](architecture-decisions.md)
