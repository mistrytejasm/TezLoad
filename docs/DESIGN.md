# TezLoad design

## Processes
Browser extension -> `tezload-host.exe` (native messaging) -> named pipe (current user) -> `TezLoad.exe`.
There is no network port, so websites cannot reach the app directly.

## Threads inside TezLoad.exe
- **UI thread**: Qt widgets only.
- **Engine thread**: one asyncio loop. It owns every download task and the SQLite writer.
- **Helper threads**: FTP and blocking calls. yt-dlp and ffmpeg are separate processes.

The UI sends *commands* (`core/events.py`) to the engine with `loop.call_soon_threadsafe`.
The engine sends *events* back through one Qt signal, which moves them to the UI thread.
Progress events are limited to about 4 per second per download.

## Layers (an arrow means "may import")
`ui -> core -> engine, media, storage`. `engine`, `media` and `storage` may import only
`core/models.py` and `core/events.py` from `core`. `ipc/protocol.py` holds only message
and URL rules, so `core` may use it too. Nothing below `ui` imports Qt widgets.

## Status flow
queued -> probing -> downloading -> (merging) -> completed.
Any active state can become paused or failed. Paused and failed can go back to queued.

## Saving progress safely
Once a second: copy the segment positions, flush the file and `os.fsync`, then save the COPIED
positions. After a crash the database can only be behind the file, never ahead of it.

## Resume rules
Send `Range` and `If-Range` with a strong ETag, or Last-Modified when there is no strong ETag.
A `200` answer, or a different size, means the file changed: stop and ask "restart or cancel".
A `206` whose own ETag differs from the saved one is also treated as changed.

## Trust
URLs, file names, headers and extension messages are untrusted. `ipc/protocol.py` checks
messages, `engine/files.py` cleans names, and cookies stay in memory and out of logs.

## Engine files
- `core/manager.py`: owns all downloads, runs commands, sends events.
- `engine/transfer.py`: part file, safe saving, progress and finishing, shared by HTTP and FTP.
- `engine/http_task.py`, `engine/ftp_task.py`: one download each.
- `engine/segments.py`: which connection downloads which bytes.
- `engine/net.py`: redirects, cookies, logins, proxy, error texts.
- `core/instance.py`: a lock, so two engines never use the same data folder.
