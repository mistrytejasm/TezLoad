# Progress window

**Status:** Implemented.

## Overview

Each download that you start gets its own small window with speed, time left and the parts of the file. You can close it; the download goes on.

![Progress window](../images/progress.png)

## For the user

- It opens by itself after **Download now**. Switch: Settings, "Show a progress window when I start a download".
- **Ctrl+I** opens it for the selected download.
- Buttons: Pause or Resume, Cancel download, Open, Show in folder, and "Hide the parts".

## Inside

```
  Download now
      |
      v
  Engine adds it --> number 12
      |
      v
  MainWindow remembers "_soon = 12"
      |                                the list learns about 12 a moment later
      v
  ProgressWindow(12)  <--- DownloadModel.refreshed --- progress events
```

**Sequence:** the answer "number 12" and the event "download 12 was added" take different ways. If the answer is first, the window waits until the list knows the number.

**Data flow:** `Row` of `DownloadModel` -> texts and bar. The window has no data of its own, so it can never show something else than the list.

## Source

| Part | File | Name | Responsibility |
|---|---|---|---|
| Window | `tezload/ui/progress_window.py` | `ProgressWindow` | Show one download |
| Opening | `tezload/ui/main_window.py` | `_started`, `do_progress` | When, and which |
| Numbers | `tezload/ui/formatting.py` | - | "12.5 MB/s", "2 min" |

## In the source

**In the source:** `ProgressWindow._show_buttons` in `tezload/ui/progress_window.py`.

| State | Visible buttons |
|---|---|
| Running | Pause, Remove |
| Waiting, paused or failed | Resume, Remove |
| Finished | Open file, Show in folder |

Only useful buttons are visible: a finished download can be opened, a running one can be paused.

## Dependencies

Only PySide6 and the model.

## Failures

| Situation | Reaction |
|---|---|
| The size is unknown | A bar without percent |
| The download is removed | The window closes |
| Many downloads at once | The windows are placed side by side (`side_by_side`) |

**Missing:** the windows do not open again after a restart. A video shows no parts.

## In production

All windows are refreshed together, at most 4 times a second. A closed window costs nothing.

## Build it

First show the numbers of one download in a label, then add the bar and the buttons. **Common mistake:** a timer in each window that asks the engine; let the data come to you.

**Tests:** 11 tests in `tests/ui/test_progress_window.py`.

---
Previous: [Audio only](audio-only.md) · [All documents](../README.md) · Next: [Speed limit and network speed](speed-limit-and-network-speed.md)
