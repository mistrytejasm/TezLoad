# Contracts between the parts

Types: `core/models.py`. Events (engine -> UI): `core/events.py`. Engine calls: `core/api.py`.
Browser messages: `docs/PROTOCOL.md`. Only the lead edits these files.

## `core/service.py` (lead)
```python
service = EngineService(emit)  # emit(event) is called on the ENGINE thread
service.start()  # raises AlreadyRunning if another engine is active
future = service.call("pause", 5)  # any Api method; concurrent.futures.Future
future = service.browser_request(msg)  # Future[dict]: the full reply for one protocol message
service.stop()  # pauses, saves, joins the thread
```
The UI turns `emit` into one Qt signal (`ui/bridge.py`), so slots run on the UI thread.

## `ipc/pipe_server.py` (storage-ipc-dev), runs on the UI thread
```python
server = PipeServer(handle, parent=None)   # handle(msg: dict) -> concurrent.futures.Future[dict]
server.start() -> bool                     # current user only; name from pipe_name()
server.show_requested                      # Signal, from {"type": "show"}
server.stop()
ask_to_show() -> bool                      # plain Python, no Qt: tells a running app to show itself
pipe_name() -> str                         # contains the user's SID or a hash of the data folder
```
`ask_to_show` and `pipe_name` live in `ipc/pipe_client.py`, which does not load Qt; import them from
there. A reply to `show`, or to a message without a usable id, has the id `""`.
The pipe name depends on `config.data_dir()`, so tests never reach the real app.
On Ubuntu it is a Unix socket (`ipc/unixsec.py`). The functions are the same.

## `ipc/registration.py` (storage-ipc-dev)
```python
register(host_exe: Path, folder: Path) -> list[str]   # writes the manifest and HKCU keys
unregister() -> None
host_path() -> Path    # tezload-host.exe when packaged; a small .bat made in data_dir() from source
```
`register` and `unregister` take `root=`; tests must pass their own. Browsers: Chrome, Brave, Edge,
Chromium. Extension ID: `branding.EXTENSION_ID`.

## `media/` (media-dev)
```python
# probe.py
async def probe_media(url, context: RequestContext) -> MediaInfo         # cancel kills the process tree
# media_task.py
class MediaTransfer: __init__(download, env: Env); async def run()       # like HttpTransfer
# tools.py
find_tools() -> Tools(ytdlp, deno, ffmpeg, ffprobe)   # Paths; DownloadError(TOOL) if one is missing
async def tool_status(check: bool) -> list[ToolStatus]
async def update_tool(name, progress: Callable[[int, int | None], None]) -> ToolStatus
async def roll_back_tool(name) -> ToolStatus
```
Tool folders, first match wins: env `TEZLOAD_TOOLS`, `config.tools_dir()`, `<project>/tools/bin`.
Updates always go to `config.tools_dir()`. `MediaTransfer` uses `env.set_status`, `env.emit`
(`ProgressChanged`), `env.store.update`, `env.buckets[*].rate` and `env.context`, exactly as
`engine/transfer.py` does, and fills `file_name`, `total_bytes`, `done_bytes`. It must end with
`env.set_status(item, Status.COMPLETED)`. Cancelling the task pauses it.

## `grabber/crawler.py` (media-dev)
```python
class Grabber: __init__(job_id, options: GrabOptions, emit, config: EngineConfig); async def run()
```
It emits `GrabFound`, `GrabProgress` and `GrabFinished`. Cancelling `run()` stops it (`stopped=True`).

## The parts in one picture

```
  extension --> native host --> pipe server --> EngineService
                                                  |     ^
                        window (UI thread) -------+     |
                          ^     calls                   |
                          |                             v
                          +------ events ---------- Engine
                                                    |   |   |
                                                    v   v   v
                                               media/  grabber/  storage/
```

## Downloads and queues
- Every download has a `queue_id` (main queue = 1). `queued` means "waiting for its queue".
- `add(start_now=True)` and `resume()` start at once. Queue limits apply to what the queue starts.
- A browser download, file or video, is stored at once, but held until `confirm()`.
- `ConfirmDownload.checking` means that the size is still being looked up. `LinkChecked` brings it.
- `DownloadAdded.download` is a copy. The UI keeps its own list and applies events to it.
