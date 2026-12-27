# Contracts between the parts

Types: `core/models.py`. Events (engine -> UI): `core/events.py`. Engine calls: `core/api.py`.
Browser messages: [PROTOCOL.md](PROTOCOL.md). How the parts work together: [DESIGN.md](DESIGN.md).
Change these files with care, because several parts depend on them.

## `core/service.py`
```python
service = EngineService(emit, **engine_options)  # emit(event) is called on the ENGINE thread
service.start()  # raises AlreadyRunning if another engine is active, or the error of the database
future = service.call("pause", 5)  # any Api method; concurrent.futures.Future
future = service.browser_request(msg)  # Future[dict]: the full reply for one protocol message
service.stop()  # pauses, saves, joins the thread
```
The UI turns `emit` into one Qt signal (`ui/bridge.py`), so slots run on the UI thread.

## `ipc/pipe_server.py`, runs on the UI thread
```python
server = PipeServer(handle, parent=None)   # handle(msg: dict) -> concurrent.futures.Future[dict]
server.start() -> bool                     # current user only; False when the name is taken
server.show_requested                      # Signal, from {"type": "show"}
server.stop()
ask_to_show() -> bool                      # plain Python, no Qt: tells a running app to show itself
pipe_name() -> str                         # "tezload-" + 32 hex digits, made from the user and the data folder
```
`ask_to_show` and `pipe_name` live in `ipc/pipe_client.py`, which does not load Qt; import them from
there. A reply to `show`, or to a message without a usable id, has the id `""`.
The pipe name depends on `config.data_dir()`, so tests never reach the real app.
On Ubuntu it is a Unix socket in `/run/user/ID`, or in the private folder `/tmp/tezload-ID` if the first
does not exist (`ipc/unixsec.py`). The functions are the same.

Limits for the clients: 100 at once, 32 running requests for each, 30 seconds without a message, 16 MiB of
answers that were not read.

## `ipc/registration.py`
```python
register(host_exe: Path, folder: Path, *, root=ROOT) -> list[str]   # the browsers that worked
unregister(*, root=ROOT) -> None
host_path() -> Path    # the host when packaged; from source a small .bat or .sh made in data_dir()
```
| | Windows | Ubuntu |
|---|---|---|
| Manifest | One file in `folder` | One file for each browser, in its folder in `~/.config`. `folder` is not used |
| Which browsers | Always all four, through keys in HKCU | Only those whose folder exists |
| `root` | A registry path | A folder |

Tests must pass their own `root`. Browsers: Chrome, Brave, Edge, Chromium. Extension ID:
`branding.EXTENSION_ID`. The Windows installer writes the same keys itself (`packaging/tezload.iss`). On
Ubuntu the installed app registers at every start.

## `media/`
```python
# probe.py
async def probe_media(url, context: RequestContext, proxy=None, longest=5000) -> MediaInfo
                                                     # cancel ends yt-dlp and all it started
# media_task.py
class MediaTransfer: __init__(download, env: Env); async def run()       # like HttpTransfer
# tools.py
find_tools() -> Tools(ytdlp, deno, ffmpeg, ffprobe)   # Paths; DownloadError(TOOL) if one is missing
async def tool_status(check: bool = False, *, proxy=None) -> list[ToolStatus]
async def update_tool(name, progress: Callable[[int, int | None], None], *, proxy=None) -> ToolStatus
async def roll_back_tool(name) -> ToolStatus
```
Tool folders, first match wins for each tool:
1. the environment variable `TEZLOAD_TOOLS`,
2. the current version in `config.tools_dir()/active.json`, then the one before it,
3. `config.tools_dir()` itself (the supplied copy on Windows),
4. `config.install_dir()/tools/bin` (the supplied copy on Ubuntu, and `tools/bin` of the project from source).

Updates go to a new folder in `config.tools_dir()`. `MediaTransfer` uses `env.set_status`, `env.emit`
(`ProgressChanged`), `env.store.update`, `env.buckets[*].rate` and `env.context`, exactly as
`engine/transfer.py` does, and fills `file_name`, `total_bytes`, `done_bytes`. It must end with
`env.set_status(item, Status.COMPLETED)`. Cancelling the task pauses it.

## `grabber/crawler.py`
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
- `add(start_now=True)` and `resume()` start at once, also when the queue is full. Such a download then
  counts when the queue looks for free places.
- A browser download, file or video, is stored at once. With `confirm_browser_downloads` (on at the start)
  it is held until `confirm()`, and `ConfirmDownload` is sent. Otherwise it starts, and
  `BrowserDownloadStarted` is sent.
- `ConfirmDownload.checking` means that the size is still being looked up. `LinkChecked` brings it.
- `NetworkSpeed` is what the whole PC receives, looked up once a second and sent when it changed.
- `DownloadAdded.download` is a copy. The UI keeps its own list and applies events to it.
