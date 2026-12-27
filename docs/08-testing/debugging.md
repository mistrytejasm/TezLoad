# Debugging

**Debugging** means finding out why the program does something else than you think.

## A good order

```
  1. repeat it    --> can I make it happen again?
  2. narrow it    --> window, engine, network, browser?
  3. look inside  --> messages, database, debugger
  4. write a test that fails
  5. repair       --> the test passes
```

## Which part is guilty?

| Question | Yes | No |
|---|---|---|
| Does it also happen with the [command line](../04-feature-guides/command-line.md)? | Engine | Window |
| Does it happen with a pasted link? | Engine or server | Extension |
| Does it happen with the local test server? | Our code | The website |

## See the messages of the app

The installed app has no log file. Start it from the source; warnings and errors appear in the terminal:

```bash
export TEZLOAD_HOME="$PWD/build/home"
.venv/Scripts/python.exe -m tezload.app
```

For more details, write a small start file of your own: it sets the level of `logging` to INFO and then calls `main` of `tezload.app`. Do not commit it.

Never add a link, a cookie or a password to a log message, not even for a short time.

## The browser

| Look at | How |
|---|---|
| Service worker | `chrome://extensions` > TezLoad > "Service worker" |
| Button on a page | The normal developer tools of the page (F12) |
| Messages to the app | `logs/host.log` in the data folder |

A line in `host.log` has time, type and result, for example `add_download ok`. No line at all means that the browser did not start the host.

## The database

```bash
.venv/Scripts/python.exe -m tezload.cli list
```

This shows the list. To see the tables, open a **copy** of `build/home/tezload.db` with a free program such as DB Browser for SQLite.

Only read. Changing rows while the app runs leads to confusing results.

## Videos

```bash
tools/bin/yt-dlp.exe --version
tools/bin/yt-dlp.exe --ignore-config -F -- "PAGE ADDRESS"
```

If this fails too, the problem is yt-dlp or the site. Try a newer version first.

## Typical problems

| What you see | Often the reason |
|---|---|
| The window freezes | Something slow runs on the UI thread |
| All downloads stop for a moment | Something blocks the engine thread, such as `time.sleep` |
| "Unknown call: ..." | The name is missing in `core/api.py` |
| A test passes alone but fails with others | It leaves something behind |
| "This database was made by a newer version" | You switched to an older branch. Use another `TEZLOAD_HOME` |
| A dialog does not react to an answer | It was already closed; see `owner` in `Bridge.call` |

## A breakpoint

Write `breakpoint()` in the code and start from the terminal. The program stops there. `p name` shows a variable, `n` goes one line further, `c` continues. While the engine thread stands still, no download moves; that is normal. In a test, use `pytest -s`.

## asyncio

Set `PYTHONASYNCIODEBUG=1` to see coroutines that were never awaited and steps that block for too long.

---
Previous: [Test cases by feature](test-cases.md) · [All documents](../README.md) · Next: [Build a download manager from scratch](../09-build-from-scratch/README.md)
