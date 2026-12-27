# System architecture diagrams

## 1. The whole system

```
 +-------------------- your PC -------------------------------------------------+
 |                                                                              |
 |  +---- browser -----+   JSON    +-------------+   JSON    +---- TezLoad ----+ |
 |  | extension        |---------->| tezload-host|---------->| UI thread       | |
 |  |                  |<----------|             |<----------| engine thread   | |
 |  +------------------+  stdin/   +-------------+   pipe    +---+------+------+ |
 |                        stdout                                 |      |        |
 |        +------------------------------------------------------+      |        |
 |        v                          v                                  v        |
 |  tezload.db                 downloaded files                 yt-dlp, ffmpeg   |
 |  (list, settings)           (Downloads/TezLoad)              Deno             |
 +-------------------------------------|----------------------------|-----------+
                                       v                            v
                                  web servers                  video sites
```

**Explanation.** Everything runs on your PC. There is no TezLoad server.

1. The extension notices a download and sends a message to the host.
2. The host checks it and passes it through the pipe.
3. The engine thread loads the file and stores its state in the database.
4. For videos it starts yt-dlp, which uses Deno and ffmpeg.

## 2. The components inside the app

```
 +------------------------------- UI thread --------------------------------+
 |  MainWindow   dialogs   ProgressWindow   Tray            PipeServer      |
 |       \          |           /            /                  |           |
 |        +------ Controller --+------------+                   |           |
 |                    |      \                                  |           |
 |                 Bridge     DownloadModel                     |           |
 +--------------------|-----------------------------------------|-----------+
                 call |  ^ events                               | request
 +--------------------v--|-------- engine thread ---------------v-----------+
 |                     Engine <----------------------- BrowserRequests      |
 |       +---------+-----+------+-----------+---------------+               |
 |       v         v            v           v               v               |
 |  QueueRunner  Scheduler  DownloadManager  Grabber   stores (SQLite)      |
 |                              |                                           |
 |            +-----------------+-----------------+                         |
 |            v                 v                 v                         |
 |       HttpTransfer      FtpTransfer      MediaTransfer                   |
 +--------------------------------------------------------------------------+
```

**Explanation.** The thick border between the threads is crossed only by `Bridge`, `PipeServer` and `EngineService`.

1. A window calls a method of `Controller` or `Bridge`.
2. `EngineService` carries it to the engine thread.
3. `Engine` checks the wish and gives it to the right part.
4. Results come back as events.

More: [Component architecture](../02-architecture/component-architecture.md).

## 3. Window and engine

```
   window                         engine
     | ---- call(name, ...) ------> |
     | <--- answer (Future) ------- |     exactly one answer
     |                              |
     | <--- event ----------------- |     whenever something happens
     | <--- event ----------------- |
```

**Explanation.** TezLoad has no "frontend" and "backend" on different computers, but the two threads talk in a similar way: requests, answers and messages. The contract is `tezload/core/api.py`.

## 4. The packed program

```
  Windows                                       Ubuntu
  %LOCALAPPDATA%\Programs\TezLoad               /opt/tezload
   |-- TezLoad.exe                               |-- TezLoad
   |-- tezload-host.exe                          |-- tezload-host
   |-- _internal\   Python, Qt, code             |-- _internal/
   |-- extension\                                |-- extension/
   `-- LICENSE.txt, notices                      |-- tools/bin/   video tools
  %LOCALAPPDATA%\TezLoad                         `-- LICENSE.txt, notices
   |-- tools\       video tools                 ~/.local/share/tezload
   |-- tezload.db   list, settings               |-- tezload.db
   `-- logs\host.log                             `-- logs/host.log
```

**Explanation.** Program and data are apart, so an update can replace the program without touching your list.

---
Previous: [Performance](../05-system-design/performance.md) · [All documents](../README.md) · Next: [Sequence diagrams](sequence-diagrams.md)
