# Performance

## Measured

From the [test report](../TEST_REPORT.md), on one PC with a local server. Your numbers will differ.

| Connections | Server limits each connection to 2 MB/s | No limit |
|---|---|---|
| 1 | 1.9 MB/s | 187.8 MB/s |
| 4 | 7.9 MB/s | 186.4 MB/s |
| 8 | 15.6 MB/s | 186.7 MB/s |
| 16 | 29.2 MB/s | 173.4 MB/s |

**What it shows:** if the server limits each connection, 8 connections are 8 times faster. Without that limit they do not help, and 16 are even slower.

The same numbers as bars, with the limit of 2 MB/s for each connection:

```
   1 connection   |##                              1.9 MB/s
   4 connections  |########                        7.9 MB/s
   8 connections  |################               15.6 MB/s
  16 connections  |#############################  29.2 MB/s
```

## Memory

- Bytes go from the network directly to the disk. The size of the file does not matter.
- The list of downloads is completely in memory. 5000 are fine.
- yt-dlp and ffmpeg need their own memory.

## CPU

| Work | How heavy |
|---|---|
| Copying and decrypting bytes | Light at normal speeds |
| Joining picture and sound | Light: only copying |
| Converting sound | Heavy, for a short time, in another process |
| Reading HTML in the grabber | Medium, in a helper thread |

Python is slower than C, but at normal line speeds the network is the limit and not Python.

## Disk

- One part file, written at the right places. Nothing is joined at the end, so no second copy is needed.
- **Videos** need about twice the space while joining.
- Renaming inside a folder takes no time, also for 50 GB.
- Flushing once a second costs speed, but protects your progress.

**Weak point:** pieces are written on the engine thread. At very high speeds a flush in a helper thread can hold up the next write for 0.1 to 0.4 seconds, and with it all other downloads.

## The window

- The table paints only visible rows.
- Changes are collected for 40 or 250 ms.
- `test_five_thousand_rows_are_fast` and `test_twenty_active_downloads_never_freeze_the_window` guard this.

## Many downloads at once

```
  3 downloads x 8 connections = 24 connections      good
 50 downloads x 32 connections = 1600 connections   servers and router will not like it
```

There is no global limit for connections. The limit of the queue (3) is the practical protection.

## How to measure

```bash
.venv/Scripts/python.exe -m tests.speed
.venv/Scripts/python.exe -m tests.endurance 10      # minutes; without a number 120
```

`tests/speed.py` compares different numbers of connections. `tests/endurance.py` runs for a long time and watches the memory. A two-hour run with the current version was NOT TESTED.

**Rules:** measure before you improve; change one thing at a time; measure several times; use a local server, because the internet is never the same twice.

## Possible improvements, not built

1. A writer thread with a short line.
2. One shared HTTP session for many small files of one server.
3. Start with few connections, and add more only if the speed grows.
4. Load the list in pages when it is very long.

---
Previous: [Security](security.md) · [All documents](../README.md) · Next: [System architecture diagrams](../06-diagrams/system-architecture.md)
