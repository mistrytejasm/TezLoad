# TezLoad design

How the parts work together. The exact calls are in [CONTRACTS.md](CONTRACTS.md), the messages of the
browser in [PROTOCOL.md](PROTOCOL.md), and the reasons for the choices in [DECISIONS.md](DECISIONS.md).

[Processes](#processes) · [Threads](#threads) · [Layers](#layers) · [Start and stop](#start-and-stop) ·
[Status](#status-of-a-download) · [One file](#download-of-one-file) · [Saving](#saving-progress-safely) ·
[Resume](#resume-rules) · [Errors](#errors-and-retries) · [Browser](#a-download-from-the-browser) ·
[Videos](#videos) · [Queues](#queues-schedule-and-when-finished) · [Tools](#updates-of-the-video-tools) ·
[Database](#database) · [Files on the disk](#files-on-the-disk) · [Security](#security) ·
[Performance](#performance) · [Source files](#source-files)

## Processes

```
  Chrome / Brave / Edge / Chromium
  +--------------------------+
  | extension                |
  +-----------+--------------+
              | native messaging: length + JSON on stdin/stdout
              v
  tezload-host   (started by the browser, passes on checked messages)
              |
              | Windows: named pipe      Ubuntu: Unix socket
              | (both only for the same user)
              v
  TezLoad   (window + engine)
              |
              +--> yt-dlp --> Deno, ffmpeg      one group for each video
              +--> ffprobe                      checks a finished video
              +--> Microsoft Defender           only on Windows, only when switched on
```

There is no network port, so a website cannot reach the app directly. On Windows the programs are
`TezLoad.exe` and `tezload-host.exe`; on Ubuntu they have no ending. Both share one `_internal` folder.

When TezLoad ends, its tools end too: on Windows through a job object, on Ubuntu through a process group
with a small guard process (`media/process.py`).

## Threads

```
  UI thread (Qt)                               engine thread (one asyncio loop)
  +-------------------------+                  +---------------------------------+
  | windows, tray           |  service.call()  | Engine, DownloadManager, queues |
  | PipeServer              | ---------------> | every download is a task        |
  |                         |  Future          | SQLite connection               |
  |                         | <--------------- |                                 |
  |                         |  events          |                                 |
  |                         | <--------------- |                                 |
  +-----------+-------------+  one Qt signal   +----------------+----------------+
              |                                                 |
              v                                                 v
     2 "ui-helper" threads                             helper threads
     files, folders, xdg-open                  flush, checksum, move, FTP, keyring
```

- The UI asks with `Bridge.call("pause", 5)`. `EngineService.call` starts the method of that name on
  the engine loop with `asyncio.run_coroutine_threadsafe` and gives back a `concurrent.futures.Future`.
  Only names from `core/api.py` are allowed.
- The engine answers with *events* (`core/events.py`). `ui/bridge.py` moves them, and the results of the
  calls, to the UI thread through queued Qt signals.
- `core/events.py` also has *command* classes, such as `PauseDownload`. The window does not use them. They
  are a second way into `DownloadManager.handle()`, and only the tests use it now.
- `ProgressChanged` comes at most about 4 times a second for each download.

The command line (`tezload/cli.py`) has no engine thread and no window. It uses `DownloadManager`
directly in its own loop.

## Layers

An arrow means "may import".

```
  ui ----> core ----> engine, media, grabber, storage, ipc/protocol, ipc/registration
  ui ----> ipc/pipe_server, ipc/pipe_client, ipc/protocol
  media, grabber ----> engine
  engine, media, grabber, storage ----> core/models, core/events   (nothing else of core)
  native_host ----> config, ipc/framing, ipc/pipe_client, ipc/protocol
```

- `core` loads `media`, `grabber` and `ipc/registration` only when they are needed.
- `ipc/protocol.py` holds only the message and URL rules, so every layer may use it.
- Nothing below `ui` uses Qt widgets. `ipc/pipe_server.py` uses `QtCore` and `QtNetwork`; the rest of
  `ipc` and the host do not load Qt, so the host starts fast.

## Start and stop

```
  TezLoad starts
     |
     v
  does another copy answer "show"? --yes--> that window comes to the front, this copy ends
     | no
     v
  engine thread: lock engine.lock --taken--> try "show" for about 3 s, else a message
     |
     v
  open the database, run migrations
  downloads that were "running" in the last session become "paused"
     |
     v
  delete leftovers: media-temp (can hold a cookie file), private part files
     |
     v
  start the pipe server, show the window, first start: welcome steps
```

Stopping (Exit, sign-out, `SIGTERM` on Ubuntu, or the installer): close the pipe, stop schedules and
grabber, pause every download, save, delete unfinished private downloads, close the database, release
the lock. The engine thread is joined before the process ends.

## Status of a download

```
                    +-----------------------------------------------+
                    v                                               |
  (added) ----> queued ----> probing ----> downloading ----> merging ----> completed
                 ^  |           |               |     (videos)  |             ^   |
                 |  |           |               +-------------- | ------------+   |
                 |  v           v               v               v                 |
                 |  +-------- paused  or  failed <--------------+                 |
                 |               |          |                                     |
                 +---------------+----------+-------------------------------------+
                      resume, try again, "download again", stop of a queue
```

| From | To |
|---|---|
| queued | probing, paused, failed |
| probing | downloading, queued, paused, failed |
| downloading | merging, completed, queued, paused, failed |
| merging | completed, queued, paused, failed |
| paused | queued, failed |
| failed | queued |
| completed | queued |

The table is `_NEXT` in `core/models.py`. Every other change raises an error.

## Download of one file

```
  add() --> queued --> probe: GET with "Range: bytes=0-0", follows up to 10 redirects
                          |
                          v
              name, size, ETag, Last-Modified, can it resume?
                          |
          +---------------+----------------+
          | yes, and the size is known     | no
          v                                v
   split in up to 32 parts           one connection
   (each at least 1 MiB)             a cut starts again from zero
          |                                |
          v                                |
   a free connection takes half            |
   of the largest running part             |
          +---------------+----------------+
                          v
        size right? --> checksum right (if given)? --> rename NAME.tezpart to NAME
                          v
                      completed --> mark "from the internet" (Windows) --> virus scan (if on)
```

Before the first byte, TezLoad checks the free space and reserves the name. An existing file is replaced
only if the user chose that. FTP and FTPS (`engine/ftp_task.py`) use one connection and the same saving.

## Saving progress safely

```
  every second:   copy the positions --> flush the file, fsync --> save the COPIED positions
                                                                   (SQLite, synchronous = FULL)
  crash here:     nothing saved yet      old positions             new positions
  after restart:  old positions          a part is loaded twice    continues exactly
```

After a crash the database can only be behind the file, never ahead of it.

**Videos are different.** yt-dlp writes the parts and does not force them to the disk. TezLoad keeps a
small file `tezload.json` next to them with the chosen quality, the sizes and the complete parts. Only the
finished file is flushed. So after a power cut a half-finished video can be damaged.

## Resume rules

Each part asks with `Range` and `If-Range`. `If-Range` holds the strong ETag, or Last-Modified when there
is no strong ETag. A weak ETag (`W/"..."`) is compared, but never sent in `If-Range`.

First, before the parts, the size, ETag and Last-Modified of the file are compared with the saved ones. If
something was saved before and the server now sends nothing to compare, that counts as "changed".

| Answer to a part | What it means |
|---|---|
| `206`, right place, same size and same ETag or date (or none sent) | Good, write the bytes |
| `206` with another ETag, date or full size | The file changed |
| `206` with a wrong start, or compressed | Try again |
| `200` with the same size and the same ETag or date | The server ignored the request. Try again |
| `200` with anything different, or `416` | The file changed |

"The file changed" stops the download and asks: restart from zero, or remove. Bytes of two versions are
never joined.

## Errors and retries

| Problem | What happens |
|---|---|
| Connection lost, server silent for 30 s, no connection in 15 s | Try again |
| 408, 425, 429, 500, 502, 503, 504 | Try again. `Retry-After` is respected |
| 429 or 503 while several connections run | The extra connections stop, the others go on |
| `Retry-After` of more than 10 minutes | Failed: "The server asks us to wait ... minutes" |
| 403, 404, 410 with saved bytes | Failed: "The link has expired. Give a new link." |
| 403, 404, 410 without saved bytes | Failed with the number of the error |
| 401 | Failed: the site needs a login |
| 407 | Failed: the proxy needs a login |
| Certificate not trusted, more than 10 redirects | Failed at once |
| Disk full, drive unplugged, file in use | Failed. The saved progress stays |
| Wrong checksum | Failed. The file never gets its final name |
| Something unexpected | Failed: "Something went wrong". Only the type and place of the error go to the log, never its text |

**Waiting:** 1, 2, 4 ... up to 60 seconds, multiplied by a random number from 0.5 to 1. After 8 failures in
a row without a new byte, the download fails. New bytes set the count back to zero.

Every failure has a code (`ErrorCode` in `core/models.py`): `network`, `http_status`, `file_changed`,
`link_expired`, `disk_full`, `disk_error`, `checksum`, `auth`, `protected`, `tool`, `unsupported`, `internal`.

## A download from the browser

The one rule: unless the app says "accepted", the browser keeps the file.

```
  browser             extension                       host            app
     | download starts   |                             |               |
     |------------------>| own rules: site, POST form? |               |
     |<---- pause -------|                             |               |
     |                   | get_settings -------------->|-------------->|
     |                   |<------------- captureEnabled ---------------|
     |                   | type, size, Alt key?        |               |
     |                   | add_download + cookies ---->|-------------->| stored, held
     |                   |<------------- accepted ---------------------|
     |<-- cancel, erase -|                             |               | asks the user
     |                   |                             |               |
     |  no answer in 5 s, an error, or "no":           |               |
     |<---- resume ------|                             |               |
```

- Downloads that come from a sent form (POST) always stay in the browser, because asking twice could
  repeat an order.
- The app refuses a request that is older than 3.5 seconds. Without this, both could download the file.
- The host waits 4 seconds for the app, and the extension waits 5 seconds in total.
- If the browser stops the extension in the middle, the paused download is resumed when the extension
  wakes up (an alarm does this after 30 seconds).
- With "Ask me before each download from the browser", the download is *held* until the user answers.
  If the size is not known, the app asks the server first and opens the window after 3 seconds at the latest.

## Videos

```
  look-up                                         download
  -------                                         --------
  page address                                    chosen quality (1 or 2 streams)
      |                                               |
      v                                               v
  yt-dlp --dump-single-json                       own folder "NAME [id].tezpart"
  (at most 180 s)                                     |
      |                                               v
      v                                           yt-dlp loads the parts  (downloading)
  protected? --> refused                              |
      |                                               v
      v                                           ffmpeg joins or converts (merging)
  list: video + audio, video, audio                   |
                                                      v
                                                  ffprobe: right streams, right height?
                                                      |
                                                      v
                                                  flush, move to the final name, completed
```

**In the browser** the look-up can start before the click. It starts when a visible video of more than 5
seconds, which is not a loop, has loaded. It does not start in private windows, or while "Use my sign-in
for videos" is on. The extension asks about the page first. After 4 seconds it also asks about a stream
that the browser saw, and after 15 seconds it accepts that answer. It keeps an answer for 25 minutes, and
the app for 30.

**Secrets:** cookies and logins for yt-dlp are in a private file in `media-temp`, not on the command line,
because other programs can read a command line. The file is deleted when yt-dlp ends.

If the speed limit changes by more than 20%, yt-dlp is started again with the new limit and continues.

## Queues, schedule and when finished

- `queued` means "waiting for its queue". A running queue starts its downloads in order, up to its limit.
- `resume()` and "Download now" start at once, even if the queue is full. Such a download then also
  counts for the limit.
- The clock looks at the schedules every 5 seconds. TezLoad must be running.
- When a queue with a "when finished" action has ended and nothing else runs or waits for an answer, a
  60 second countdown begins. A new download stops it, and it begins again after that one.

## Updates of the video tools

```
  "Update" --> newest release of the known GitHub project (another owner is refused)
                  |
                  v
          download into a new folder --> SHA-256 equal to the published one? --no--> delete, keep old
                  | yes
                  v
          unpack only the known files --> does it start? --no--> delete, keep old
                  | yes
                  v
          active.json names the new folder. The version before stays for "Go back"
```

The search order is: `TEZLOAD_TOOLS`, the version in `active.json`, the one before it, the `tools` folder
in the data folder, and `tools/bin` next to the program (Ubuntu package and source).

## Database

SQLite file `tezload.db` with a write-ahead log (WAL) and `synchronous = FULL`. Only the engine thread uses it.

```
  categories 1 ---- n downloads n ---- 1 queues
                        1
                        |
                        n
                     segments                    settings (key, value as text)
```

| Table | Content |
|---|---|
| `downloads` | Link, name, folder, sizes, status, ETag, queue, checksum, error, times |
| `segments` | First byte, last byte and position of each part. Deleted with its download |
| `queues` | Name, limit, schedule, action at the end. Number 1 is the main queue |
| `categories` | Name, file types, folder |
| `settings` | One row for each setting |

`MIGRATIONS` in `storage/db.py` is a numbered list, and `PRAGMA user_version` says how many have run.
Old entries are never changed. A database of a newer version is refused.

Not in the database: passwords, cookies, and downloads from private windows.

## Files on the disk

The data folder is `%LOCALAPPDATA%\TezLoad` on Windows and `~/.local/share/tezload` on Ubuntu.

| Name | What it is |
|---|---|
| `tezload.db`, `-wal`, `-shm` | The database |
| `engine.lock` | Only one engine at a time |
| `logs/host.log`, `host.old.log` | Time, type and result of each browser message. A new file starts at 256 KB |
| `media-temp/` | Private files for yt-dlp, deleted after use |
| `tools/` | Video tools: the supplied ones on Windows, and updates on both systems |
| `com.tezload.host.json` | Windows: tells the browsers where the host is |

On Ubuntu that last file is in the folder of each browser, for example
`~/.config/google-chrome/NativeMessagingHosts/`.

**The app itself writes no log file.** Its messages go to the error output, which the installed Windows app
does not have. When you look for an error, start TezLoad from the source in a terminal.

## Security

| Danger | Protection | Where |
|---|---|---|
| A website or another extension talks to the app | No port. The browser starts the host only for our extension ID | `ipc/registration.py` |
| Another user of the PC | The pipe or socket is only for the same user, and the client checks who serves it | `ipc/winsec.py`, `ipc/unixsec.py` |
| Damaged or huge messages | Sizes, types and URLs are checked in the host and again in the app | `ipc/protocol.py`, `ipc/framing.py` |
| A page misuses the extension | The part that runs inside pages may ask only for a short list of actions, and only real clicks count | `extension/background.js`, `content.js` |
| Dangerous file names | Path parts, hidden letters and reserved Windows names are removed | `engine/files.py` |
| Cookies or logins reach another site | Own cookie rules. Logins belong to one exact origin | `engine/net.py` |
| Passwords on the disk | Windows Credential Manager, or the keyring on Ubuntu | `storage/logins.py` |
| Another program reads secrets from a command line | Secrets for yt-dlp are in a private file, the proxy is in the environment | `media/probe.py`, `media/process.py` |
| A changed tool | Fixed SHA-256 for the build, published SHA-256 for updates | `packaging/fetch_tools.py`, `media/updater.py` |
| A list from somebody else | An unfinished download from it may use only the user's own folders | `core/engine.py` |
| A downloaded program is opened by mistake | Windows mark "from the internet", or TezLoad asks | `engine/files.py`, `ui/system.py` |

What is **not** protected:
- Links are in the database and in exported lists as normal text, and a link can hold a secret key.
- Programs that run as the same user can read the data folder.
- The installer and the programs have no signature.

## Performance

Measured on one PC. The results are in the [test report](TEST_REPORT.md).

- Several connections help only when the server limits each one.
- HTTP bytes are written on the engine thread (FTP bytes on a thread of their own), and flushed in a
  helper thread. A flush can still hold up all downloads for 0.1 to 0.4 seconds at very high speeds.
- Large jobs are cut into pieces, so the rest keeps running: 1000 links are added in groups of 100, each
  with one database write.
- Speed limits are token buckets, one for each download and one for all. yt-dlp has its own limit, so with
  several videos at the same time the limit counts for each of them.
- A video needs about twice its size on the disk while its parts are joined or converted.
- Limits against endless work: 5000 links in one message, 500 pages for the grabber (can be changed), 2 MiB for
  one page, 180 seconds for one video look-up.

## Source files

| File | Job |
|---|---|
| `core/service.py` | Runs the engine on its thread |
| `core/engine.py` | Implements `core/api.py`: adding, settings, import, videos, grabber |
| `core/manager.py` | Owns all downloads, starts and stops their tasks |
| `core/browser.py` | Answers the messages of the extension |
| `core/queues.py`, `core/scheduler.py` | Order, limits and times |
| `core/limiter.py`, `core/network.py` | Speed limits, and the speed of the whole PC |
| `core/categories.py`, `core/transfer_list.py` | Sorting into folders, export and import |
| `core/startup.py`, `core/power.py`, `core/scan.py` | Start with the PC, sleep and shutdown, virus scan |
| `core/instance.py` | The lock for the data folder |
| `engine/transfer.py` | Part file, safe saving, progress and finishing, shared by HTTP and FTP |
| `engine/http_task.py`, `engine/ftp_task.py` | One download each |
| `engine/segments.py`, `engine/retry.py` | Which connection loads which bytes, and the waits |
| `engine/net.py`, `engine/files.py` | Redirects, cookies, logins, proxy; names, disk, checksum |
| `media/probe.py`, `media/formats.py` | Look-up of a video, list of qualities, readable errors |
| `media/media_task.py`, `media/process.py` | Download of a video, running the tools |
| `media/tools.py`, `media/updater.py` | Finding and updating the tools |
| `grabber/crawler.py`, `grabber/filters.py` | Website grabber, `robots.txt` |
| `storage/db.py`, `repositories.py`, `organising.py`, `logins.py` | Database and saved logins |
| `ipc/framing.py`, `ipc/protocol.py` | Shape and rules of the messages |
| `ipc/pipe_server.py`, `ipc/pipe_client.py` | Both ends of the pipe or socket |
| `ipc/registration.py` | Tells the browsers where the host is |
| `ui/application.py`, `ui/bridge.py`, `ui/controller.py` | Start, connection to the engine, state of the window |
| `native_host/host.py` | The program that the browser starts |
| `extension/background.js`, `extension/lib/` | Service worker: catching, videos, links, rules |
| `extension/content.js`, `extension/click.js` | Button on videos, Alt key |
