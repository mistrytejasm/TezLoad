# System overview

This page shows the whole system. Read it first; the other pages explain one part each.

## The programs

TezLoad is not one program but a few that work together.

```
  +---------------- browser ----------------+
  | extension                               |
  |   content.js   button on videos         |
  |   background.js  catches downloads      |
  +--------------------+--------------------+
                       | native messaging (JSON over stdin/stdout)
                       v
               tezload-host                      a small helper, started by the browser
                       | named pipe (Windows) or Unix socket (Ubuntu)
                       v
  +----------------- TezLoad ---------------+
  |  UI thread            engine thread     |
  |  windows, tray  <-->  downloads, queues |----> web servers
  +---------+--------------------+----------+
            |                    |
            v                    +--> yt-dlp --> Deno, ffmpeg   (only for videos)
     your files, tezload.db
```

**Reading the diagram:** the extension notices a download and tells the host. The host checks the message and passes it to
the app. The app has two threads: one for the windows and one for the work. Videos are loaded by separate programs.

**Why a helper program?** A browser extension may not open files or talk to other programs. The browser allows exactly one
way: it starts a registered program and exchanges messages with it. That program must end when the browser wants, so it
cannot be the app itself.

**Why no web server inside the app?** Many programs open a local port for this. Then every website you visit could try to
talk to that port. A pipe that only your own user can open does not have this problem.

## The two threads

A window must react within a fraction of a second. A download waits for the network all the time. If both ran on the same
thread, the window would freeze.

```
  UI thread                                   engine thread
  ---------                                   -------------
  click "Pause"
     |  Bridge.call("pause", 5)
     +---------------------------------------> EngineService.call --> Engine.pause(5)
     |                                                                    |
     |  (the window keeps working)                                        v
     |                                                             the task is stopped,
     |                                                             positions are saved
     |            event: StatusChanged(5, paused)                         |
     | <------------------------------------------------------------------+
  the row shows "Paused"
```

The UI **asks** by calling a method by name. The engine **tells** by sending events. Neither waits for the other.
[Event-driven design](../05-system-design/event-driven-design.md) explains why this is a good idea.

## The layers

Each layer may use only the layers below it.

```
  +-----------------------------------------------------------+
  | ui            windows, tray, texts                        |
  +-----------------------------------------------------------+
  | core          manager, queues, settings, browser requests |
  +-------------+---------------+---------------+-------------+
  | engine      | media         | grabber       | storage     |
  | HTTP, FTP   | videos        | websites      | SQLite      |
  +-------------+---------------+---------------+-------------+
  | core/models.py, core/events.py    plain data for everybody|
  +-----------------------------------------------------------+

  ipc: the pipe and the message rules, used by ui, core and the host
```

- `engine`, `media`, `grabber` and `storage` never import the UI. So the engine can run without a window, and the
  [command line](../04-feature-guides/command-line.md) does exactly that.
- `media` and `grabber` use parts of `engine`, such as the HTTP session.
- `core/models.py` and `core/events.py` hold only data. Everybody may use them.

## Who owns which data

| Data | Owner | Others get |
|---|---|---|
| The list of downloads | `DownloadManager` on the engine thread | Copies, in events and in the snapshot |
| The database connection | The engine thread | Nothing: SQLite must stay on the thread that opened it |
| Cookies and logins of a request | `DownloadManager`, in memory only | Only the transfer that needs them |
| What the window shows | `DownloadModel` on the UI thread | Its own copy of each download |

One owner for each piece of data means that no locks are needed between the threads.

## How an error travels

```
  server answers 503
     |
     v
  net.check_status        raises Temporary          "try again later"
     |
     v
  HttpTransfer._worker    waits and tries again     (nobody above notices)
     |  after 8 failures without a new byte
     v
  Backoff.wait            raises DownloadError      code + a text without links
     |
     v
  DownloadManager._run    status = failed, saved in the database
     |
     v
  event StatusChanged --> the window shows the text in the user's language
```

There are two kinds of errors. `Temporary` stays inside the engine. `DownloadError` stops the download, and its text is
made for people. More in [Reliability and recovery](../05-system-design/reliability-and-recovery.md).

## Next steps

- [Application lifecycle](application-lifecycle.md): what happens at the start and the end.
- [Component architecture](component-architecture.md): every main part in detail.
- [System architecture diagrams](../06-diagrams/system-architecture.md).

---
Previous: [Development setup](../01-getting-started/development-setup.md) · [All documents](../README.md) · Next: [Technology stack](technology-stack.md)
