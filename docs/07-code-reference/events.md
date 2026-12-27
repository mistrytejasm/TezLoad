# Events and commands

All messages are small frozen classes in `tezload/core/events.py`. The idea behind them is explained in [Event-driven design](../05-system-design/event-driven-design.md).

## The two directions

```
      window thread                          engine thread
  +------------------+   call "pause", 5   +------------------+
  | MainWindow       |-------------------->| Engine           |
  | dialogs          |                     | DownloadManager  |
  | DownloadModel    |<--------------------| Transfer         |
  +------------------+   event             +------------------+
                         StatusChanged(5, paused)

  a CALL asks for something        an EVENT tells what has happened
```

## Events: from the engine to the window

| Event | Sent when | Fields | Who reacts |
|---|---|---|---|
| `DownloadAdded` | A download was stored | `download` (copy) | List |
| `DownloadChanged` | Name, folder, queue or order changed | `download` (copy) | List |
| `DownloadRemoved` | It left the list | `download_id` | List, progress window, open question |
| `StatusChanged` | The state changed | `download_id`, `status`, `error_code`, `error_text` | List, tray, main window |
| `ProgressChanged` | Up to 4 times a second | bytes, `speed`, `eta_seconds`, `connections`, `segments` | List |
| `ResumeUnavailable` | The server cannot resume | `download_id` | List, command line |
| `FileChangedOnServer` | The file is not the same any more | `download_id` | Question |
| `ConfirmDownload` | The browser sent a download | `download_id`, `info`, `checking` | "Add a download" window |
| `LinkChecked` | A slow server has answered | `download_id`, `info` | The open or waiting question |
| `BrowserDownloadStarted` | It started without a question | `download_id` | Progress window |
| `ChooseLinks` | The browser sent many links | `links`, `context` | List with check boxes |
| `QueueStateChanged` | A queue started or stopped | `queue_id`, `running` | Side bar |
| `ListsChanged` | Categories, queues or settings changed | - | Asks for a new snapshot |
| `FinishCountdown` | Each second of the countdown | `action`, `seconds` (0 = now, `None` = cancelled) | Countdown window |
| `ExitRequested` | "Close TezLoad" after a queue | - | App ends |
| `BrowserConnected` | The extension said hello | `browser`, `version` | "Connected" line |
| `ShowWindow` | A second copy was started | - | Window comes up |
| `ScanFinished` | The virus scan has ended | `download_id`, `clean`, `text` | Message |
| `GrabFound`, `GrabProgress`, `GrabFinished` | The grabber works | `job_id` and results | Grabber window |
| `ToolProgress` | A tool is being updated | `name`, bytes | Settings |
| `NetworkSpeed` | The speed of the whole PC changed | `speed` | Status line, progress window |

## Commands

`AddDownload`, `PauseDownload`, `ResumeDownload`, `RestartDownload`, `RemoveDownload`, `RefreshLink` and `SetSpeedLimit` are handled by `DownloadManager.handle`. **Only tests send them today.** The window uses the calls below.

## Calls: from the window to the engine

`tezload/core/api.py` is the contract. `Bridge.call("name", ...)` runs the method on the engine thread.

| Group | Calls |
|---|---|
| Everything | `snapshot` |
| Adding | `check_link`, `check_duplicate`, `add`, `add_many`, `confirm` |
| Running | `pause`, `resume`, `restart`, `remove`, `refresh_link`, `pause_all`, `resume_all`, `set_speed_limit`, `edit` |
| Organising | `save_category`, `delete_category`, `save_queue`, `delete_queue`, `start_queue`, `stop_queue`, `move`, `cancel_finish` |
| Settings | `save_settings`, `save_login`, `export_list`, `import_list` |
| Videos | `probe_media`, `add_media`, `tool_status`, `update_tool`, `roll_back_tool` |
| Grabber | `start_grab`, `stop_grab` |
| Browser | `browser_state`, `register_browsers` |

## Messages of the browser

These nine types are described in [PROTOCOL.md](../PROTOCOL.md): `hello`, `add_download`, `add_links`, `probe_media`, `media_formats`, `cancel_probe`, `add_media`, `get_settings`, `status`.

## Qt signals inside the window

| Signal | From | Meaning |
|---|---|---|
| `Bridge.event` | Bridge | An event has arrived on the UI thread |
| `Bridge.failed` | Bridge | A call failed and nobody handled it |
| `Controller.status_changed` | Controller | A download has another state |
| `DownloadModel.refreshed` | Model | The collected changes are ready to paint |
| `MainWindow.exit_wanted`, `hidden_to_tray` | Main window | Exit, or hide |
| `PipeServer.show_requested` | Pipe | Another copy asked for the window |

## Add your own event

1. Add a frozen class to `events.py` and to the list `Event`.
2. Send it with `self.emit(...)` on the engine thread. Use copies, never the engine's own lists.
3. React in `Controller.on_event` or `MainWindow.on_event`.
4. Write a test with `FakeService` from `tests/ui/fake.py`.

---
Previous: [Functions](functions.md) · [All documents](../README.md) · Next: [Configuration](configuration.md)
