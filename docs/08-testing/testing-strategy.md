# Testing strategy

Tests are small programs that check the real program. TezLoad has hundreds of them, because its worst mistakes would be silent: a damaged file that looks complete.

## Kinds of tests

```
            /\
           /  \        e2e: 7 tests, a real Chromium, extension, host and app
          /----\
         /      \      integration and ui: real files, a real local server, real yt-dlp,
        /        \     real windows without a screen
       /----------\
      /            \   unit: one function, very fast, many random inputs
     /--------------\
```

| Folder | What | Needs |
|---|---|---|
| `tests/unit` | Names, parts, times, cookies, messages, packaging | Python |
| `tests/integration` | Engine with server, FTP, videos, pipe, database | The video tools |
| `tests/ui` | Windows with a pretended engine | Qt, no screen |
| `tests/extension` | JavaScript with a pretended `chrome`; two pages in Chromium | Node, Chromium |
| `tests/e2e` | From the click to the finished file | Chromium, a connection to the host |
| `tests/live` | One real website | Internet, only with `-m live` |
| `tests/speed.py`, `tests/endurance.py` | Measurements, no pass or fail in the normal run | Time |

**Continuous integration (CI)**, a server that runs the tests for each change, is **not set up**. Tests run on the developer's PC.

## The important ideas

### A server that misbehaves on purpose

`tests/server/server.py` starts a real HTTP server on the PC. It can break connections, change the file, limit the speed, answer 503, forget ranges or lie about the length. So a test can say: "break every connection after 100 KB, and the file must still be right".

### Compare all bytes

The tests do not ask "is the status completed?" only. They compare the finished file with the original.

### Random inputs

hypothesis invents thousands of inputs. Example: for every order of splits, stops and restarts, each byte is written exactly once (`tests/unit/test_segments.py`).

### Replacements instead of mocks everywhere

A **mock** or **fake** pretends to be a part of the program.

| Fake | Instead of | Why |
|---|---|---|
| `tests/ui/fake.py` | The engine | Windows can be tested alone |
| A fake clock | The real time | A week passes in a moment |
| `run_power` | Shutting down | Obvious |
| A pretended `chrome` in Node | The browser | Fast; can stop the worker at any point |

Where possible, the real thing is used: real files, a real SQLite, a real yt-dlp. A test with too many mocks only tests the mocks.

### No test may hurt the PC

**In the source:** `private_home` in `tests/conftest.py`.

It sets another data folder and another download folder for the test, both inside a temporary folder.

A **fixture** is a preparation that pytest runs before a test. `autouse=True` means: for every test, without asking. Another one makes sure that no test can shut the PC down, change the startup programs, or change the connection of the real browsers.

## A test, step by step

**In the source:** `test_a6_changed_file_is_never_joined` in `tests/integration/test_http.py`.

The test `test_a6_changed_file_is_never_joined` does this:

1. Offer a file of 2 MB, slowly, and load a part of it.
2. Change the file on the server, once while the download is paused and once while it runs.
3. Resume, or break the connections so that the engine has to ask again.
4. Expect the state "failed" with the code `FILE_CHANGED`.

## Results

`PASS` only after a test was seen passing. `NOT TESTED` always has a reason. Skipped is not passed. The results are in [TEST_REPORT.md](../TEST_REPORT.md), and what a person must try is in [MANUAL_TESTS.md](../MANUAL_TESTS.md).

## What is missing (recommended)

- CI on Windows and Ubuntu.
- A measured test coverage. No number is known today.
- Real Chrome and Brave, a real Ubuntu desktop, a screen reader.
- An automatic test of an update from an older version with a real old installer.

---
Previous: [Configuration](../07-code-reference/configuration.md) · [All documents](../README.md) · Next: [Running tests](running-tests.md)
