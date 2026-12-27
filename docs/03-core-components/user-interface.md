# User interface

The windows are made with Qt through PySide6. The code is in `tezload/ui`. The rule for all of it: **the UI never uses the network, the database or a slow disk itself.**

## The building blocks

```
   engine thread
        ^   |
   call |   | event
        |   v
  +-----------------------------------------------------------+
  | Bridge         the only door to the engine                |
  |   call()   ask the engine, get the answer later           |
  |   run()    slow local work in a helper thread             |
  |   event    signal: something happened                     |
  +-----------------------------------------------------------+
        ^   |
        |   v
  +-------------------------+     +---------------------------+
  | Controller              |---->| DownloadModel             |
  | settings, queues,       |     | one row for each download |
  | actions, no widgets     |     +-------------+-------------+
  +-------------------------+                   |
        ^                                       v
        |                              shown rows --> table
  +-----------------------------------------------------------+
  | MainWindow, dialogs, ProgressWindow, tray                 |
  +-----------------------------------------------------------+
```

## A call and its answer

**In the source:** `Bridge.call` in `tezload/ui/bridge.py`.

It passes the call to the engine and remembers three things: what to do with the answer (`then`), what to do with an error (`fail`), and the `owner`.

`owner` is the window that asked. If the user closes it before the answer comes, the answer is thrown away. Otherwise the program would write into a window that no longer exists, a classic crash
in Qt programs. When nobody handles an error, `failed` shows it as a message in the main window.

## Signals and threads

Qt objects may only be used on the UI thread. The engine calls `Bridge.emit_event` on its own thread. `emit` sends a Qt **signal**, and Qt delivers it as a message to the UI thread. So everything after it is safe.

## Screens

| Screen | File | Purpose | Loading and errors |
|---|---|---|---|
| Main window | `main_window.py` | List, filters, search, details | Before the list is there: "Loading". Errors: a message above the table |
| Add link | `add_dialog.py` | Link, name, folder, queue | "Asking the server"; a wrong link is shown under the field |
| Video | `video_dialog.py` | Qualities, subtitles, playlist | Shows how long it has been waiting; can be cancelled |
| Add many links | `batch_dialog.py` | Patterns and pasted text | Shows how many links are wrong |
| Website grabber | `grabber_dialog.py` | Choose files of a website | Shows pages and files while it runs |
| Progress | `progress_window.py` | One download | Red text and a useful button |
| Queues, Categories, Settings | `queues_dialog.py`, `categories_dialog.py`, `settings_dialog.py` | Change the rules | Wrong values are shown at the field |
| Welcome, Connect a browser | `wizard.py`, `browser_setup.py` | First steps | Each browser with its own state |
| Questions | `questions.py` | Remove, duplicate, changed file, shutdown | - |

![Main window](../images/main.png)

## The table

`DownloadModel` holds the data, and `table.py` paints only the rows that are visible. So 5000 downloads need no 5000 widgets. This idea is called **model/view**. The model also
searches, filters and sorts by itself: `Filter` decides which rows fit, and only a list of numbers changes, not the data. In Python this is much faster than the ready-made filter class of Qt.

## One question at a time

If the browser sends five downloads at once, five windows on top of each other would be terrible. `MainWindow` keeps a line of questions and shows the next one when the last is answered.

**In the source:** `MainWindow._next_question` in `tezload/ui/main_window.py`.

Is a question open? Then do nothing. Otherwise take the next one from the line, make its window, and show it. When that window closes, the function is called again.

## Texts, colours, access

- All texts come from `translations/*.json` through `tr("key")`. A missing translation falls back to English.
- Colours come from a palette with names such as `accent`. A change of the theme updates all open windows.
- Every field has a name for screen readers, and everything can be reached with the keyboard. A real screen reader was NOT TESTED.

## Failures

| Situation | Reaction |
|---|---|
| The engine does not start | A window with the reason, then the app ends |
| The engine does not answer within 4 seconds | The window appears anyway |
| A mistake in an event | It is logged without details; the app goes on |

**Missing:** window size, column widths and sorting are not remembered. `main_window.py` has more than 1000 lines and does too much.

**Tests:** `tests/ui` uses `FakeService` instead of the engine, so a window is tested without network and threads.
**Build it yourself:** [step 9 of the tutorial](../09-build-from-scratch/09-user-interface.md).

---
Previous: [Browser integration](browser-integration.md) · [All documents](../README.md) · Next: [Add a link](../04-feature-guides/add-a-link.md)
