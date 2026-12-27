# Data flow diagrams

Where data comes from, how it changes, and where it stays.

## 1. The bytes of a file

```
  server --TLS--> network buffer --64 KB or less--> _fetch --> accept() --> write_at()
                                                                |              |
                                                     cuts what is too much     v
                                                                          NAME.tezpart
                                                                               |
                                                                      flush, rename
                                                                               v
                                                                             NAME
```

**Explanation.** Bytes are never collected in memory. The arrival order does not matter, because each piece knows its place.

## 2. The state of a download

```
  Download (engine memory) --copy--> event --> DownloadModel (window)
        |
        +--> table downloads   (every change of status)
        `--> table segments    (every second)
```

**Explanation.** The engine's object is the truth. The window and the database are copies.

## 3. Files on the disk

```
  Downloads/TezLoad/                         data folder
   |-- Documents/report.pdf                   |-- tezload.db, -wal, -shm
   |-- Compressed/data.zip.tezpart            |-- engine.lock
   |-- Video/Film [ab12...].tezpart/          |-- logs/host.log
   |     |-- tezload.json                     |-- media-temp/   (cookies, short time)
   |     `-- pieces of yt-dlp                 `-- tools/        (video tools)
   `-- ~tezload-12ab....tezpart   (private, unfinished)
```

**Explanation.** Unfinished things always end in `.tezpart`. Everything else in the download folder belongs to you.

## 4. Secrets

```
  cookies (browser) --message--> RequestContext (memory) --> header, only for their site
                                        |
                                        `--> video: private file --> yt-dlp --> deleted

  password (window) --> keyring of the system --> header, only for its origin

  never: database, log, export, command line
```

**Explanation.** See [Security](../05-system-design/security.md).

## 5. Events

```
  transfer --+
  manager ---+--> emit --> Engine.emit --> Bridge --> Controller --> model, windows, tray
  grabber ---+                 |
                               `--> remembers speeds, starts the virus scan
```

**Explanation.** All events take the same way, so their order is the same for all listeners. The list is in [Events](../07-code-reference/events.md).

## 6. Settings

```
  settings window --> Engine.save_settings --> checks --> table settings
                                                 |
                                                 +--> speed limit, proxy: at once
                                                 +--> startup entry in the system
                                                 `--> ListsChanged --> windows
```

**Explanation.** A wrong value is refused before anything is changed.

---
Previous: [State machine diagrams](state-machines.md) · [All documents](../README.md) · Next: [Database ER diagram](database-er-diagram.md)
