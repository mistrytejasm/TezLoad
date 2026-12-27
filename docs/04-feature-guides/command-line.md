# Command line

**Status:** Implemented, but only in the source. The installed app does not contain it.

## Overview

The same engine without a window. It is useful for tests and for understanding, because there is no UI in between.

## For the user

```bash
# In the project folder, on Windows in Git Bash
.venv/Scripts/python.exe -m tezload.cli add https://example.com/file.zip -o D:/Downloads -c 8
.venv/Scripts/python.exe -m tezload.cli list
.venv/Scripts/python.exe -m tezload.cli resume 5
```

| Command | What it does |
|---|---|
| `add LINK` | Download. Options: `-o` folder, `-n` name, `-c` connections, `--checksum`, `--user`, `--limit 2M`, `--proxy` |
| `list` | Show the list |
| `resume N`, `restart N` | Continue, or start from zero |
| `refresh N LINK` | New link for number N |
| `remove N` | Remove; `--delete-file` also deletes the file |
| `login SITE` | Save a login; `--forget` deletes it |

Ctrl+C pauses. The exit code is 0 when the download is complete, 130 after Ctrl+C, 2 for wrong options, else 1.

## Inside

```
  main() --> InstanceLock --> asyncio.run(run_download)
                                   |
                                   v
                            DownloadManager  (no Engine, no queues)
                                   |
                                   v
                            show_event() prints one line, again and again
```

**Sequence:** add -> number -> `manager.wait(number)` -> exit code.

**Data flow:** the same database as the window, unless `TEZLOAD_HOME` names another folder.

## Source

`tezload/cli.py`: `arguments`, `run_download`, `show_event`, `main`.

## In the source

**In the source:** `show_event` in `tezload/cli.py`.

It prints one line for each progress event, a note if the server cannot resume, and the text of an error.

`emit` of the manager is just a function. The window gives one that sends Qt signals; the command line gives one that prints. This is **dependency injection** in its simplest form. `\r` moves the cursor to the start of the line, so the line is
written over itself.

## Dependencies

`argparse` and `getpass` of Python. The password is asked for and is not a parameter, because parameters are visible to other programs and stay in the history.

## Failures

| Situation | Reaction |
|---|---|
| The window runs with the same data folder | "TezLoad is already running". `list` and `login` still work |
| Unknown number | A text, exit code 1 |

**Missing:** videos, queues, categories and the settings of the window. A download added here goes directly into the download folder.

## Build it

Build the command line **before** the window. It proves that your engine does not depend on the UI.

**Tests:** `tests/integration/test_cli.py` kills the process three times and continues.

---
Previous: [Languages and themes](languages-and-themes.md) · [All documents](../README.md) · Next: [Architecture principles](../05-system-design/architecture-principles.md)
