# Build a download manager from scratch

In twelve steps you build **Mini Downloader**: a small program with a window that loads files in parts, pauses, resumes and survives a restart. It has fewer than 600 lines without the tests.

**Important:** you write the code yourself. The steps describe every file and every function in words: what goes in, what comes out, and what happens. There is nothing to copy. Mini Downloader is **not TezLoad**: it uses the same ideas in their simplest form. Each step says how TezLoad does it, and what is missing here.

## What you need to know

A little Python: functions, classes, `with`, `try`. Everything else is explained. Unknown words are in the [glossary](../glossary.md).

## The steps

| Step | You build | New ideas |
|---|---|---|
| [1](01-requirements.md) | A list of wishes | Requirements, limits |
| [2](02-architecture-design.md) | A plan on paper | Layers, threads, data |
| [3](03-project-setup.md) | An empty project that shows a window | Virtual environment, packages |
| [4](04-application-foundation.md) | Data and log | Dataclass, state machine |
| [5](05-url-processing.md) | Check of links | Never trust input |
| [6](06-download-engine.md) | The download | HTTP ranges, async, retry |
| [7](07-download-manager.md) | The list | Queue, tasks, cancel |
| [8](08-persistence.md) | A database | SQLite, migrations |
| [9](09-user-interface.md) | The window | Widgets, signals |
| [10](10-integration.md) | One program | Two threads |
| [11](11-testing.md) | Tests | A server on your PC |
| [12](12-packaging.md) | A program for others | PyInstaller |

```
  5 links --> 6 engine --> 7 manager --> 8 store
                              |
                              v
              9 window --> 10 service --> 11 tests --> 12 package
```

## How to work

1. Read "Objective" and "Concepts" first.
2. Write one function, try it, then write the next. Are you stuck? Look at the real file in TezLoad that the step names.
3. Compare with "Expected result" before you go on.
4. Tick the check list.

We built this project once, exactly as described here, to check the steps. It was tested on Windows 11 with Python 3.12: 12 tests passed, and the packed program started. Commands for Ubuntu are given too, but were NOT TESTED for this tutorial.

## After the tutorial

Ideas for your own steps, from easy to hard: a speed limit; a choice of the folder; helping the slowest part, as in [TezLoad's engine](../03-core-components/download-engine.md); a browser extension.

---
Previous: [Debugging](../08-testing/debugging.md) · [All documents](../README.md) · Next: [Step 1: Requirements](01-requirements.md)
