# Technology stack

What TezLoad is built with. "Tested with" are the versions of the test runs on 2026-12-27; `pyproject.toml` allows newer ones.

## Where each technology works

```
  Browser                  TezLoad (Python 3.12)
  +------------------+     +--------------------------------------+
  | extension        |     | window         PySide6 (Qt)          |
  | JavaScript,      |     +--------------------------------------+
  | Manifest V3      |     | engine         asyncio               |
  +--------+---------+     +-----------+------------+-------------+
           | native        | httpx     | ftplib     | SQLite      |
           v messaging     | HTTP(S)   | FTP(S)     | keyring     |
     tezload-host -------->+-----------+------------+-------------+
                 pipe      | starts: yt-dlp --> Deno, ffmpeg      |
                           +--------------------------------------+
```

## The app

| Technology | Tested with | What it does here | Why this one | Could be replaced by |
|---|---|---|---|---|
| Python | 3.12 | Language of the app and the host | Easy to read, good network libraries | Essential |
| PySide6-Essentials (Qt) | 6.12.1, needs 6.8 | Windows, tray, local pipe server (`tezload/ui`, `ipc/pipe_server.py`) | Looks good on Windows and Linux, has fast tables | PyQt6, GTK. Only `ui` and the pipe server would change |
| asyncio (part of Python) | 3.12 | Hundreds of waiting connections on one thread (`core`, `engine`) | A download mostly waits | Threads, trio |
| httpx with `socks` | 0.29.0, needs 0.28 | HTTP requests and proxies (`engine/net.py`) | Async, streaming, control over redirects | aiohttp |
| ftplib (part of Python) | 3.12 | FTP (`engine/ftp_task.py`) | Nothing to install | aioftp |
| SQLite (part of Python) | with 3.12 | List, positions, settings (`storage`) | One file, survives power cuts | Essential in practice |
| keyring | 25.7.0, needs 25 | Saved logins (`storage/logins.py`) | Uses the password store of the system | Calling each system's API directly |
| certifi | comes with httpx | List of trusted certificates (`engine/net.py`) | The same on every PC | Only the system's own list |

## Programs that TezLoad starts

| Program | Fixed version | What it does | Used by |
|---|---|---|---|
| yt-dlp | 2026.12.12 | Knows how video sites work, lists and loads their streams | `media/probe.py`, `media/media_task.py` |
| Deno | 2.9.10 | Runs small pieces of JavaScript that some sites need. yt-dlp starts it | yt-dlp |
| ffmpeg, ffprobe | 9.1 (build of 2026-12-26) | Joins picture and sound, converts sound, checks the result | yt-dlp, `media/media_task.py` |
| Microsoft Defender | what Windows has | Optional virus scan | `core/scan.py` |

If yt-dlp were removed, normal downloads would still work, but no videos. No other free tool knows as many sites, so it is
the hardest part to replace.

## The extension

| Technology | What it does | Why |
|---|---|---|
| JavaScript modules without a framework | The whole extension | Nothing to build; the folder can be loaded directly |
| Manifest V3 | The rules for modern extensions | Chrome accepts nothing else |
| Native messaging | The way to the app | The only way that the browser allows |

## For developers only

| Tool | Tested with | What it does |
|---|---|---|
| uv | - | Installs Python and the packages |
| pytest, pytest-qt, pytest-asyncio | 9.2.0, 4.5.0, 1.5.0 | Tests |
| hypothesis | 6.179.0 | Tests with thousands of random inputs |
| Playwright | 1.66.1 | Controls a real Chromium in tests |
| Node.js test runner | 22 in Docker | Tests of the extension without a browser |
| ruff | 0.17.8 | Finds mistakes and unusual style |
| PyInstaller | 6.22.3 | Packs Python and the app into a folder with a program |
| Inno Setup | 6.7.4 | Makes the Windows installer |
| dpkg-deb, Docker | Ubuntu 22.04 | Make the Ubuntu package |

## Licences

TezLoad is under PolyForm Noncommercial 1.0.0. The other parts keep their own licences. `packaging/notices.py` collects all
texts into `THIRD_PARTY_NOTICES.txt`, which is installed with the app. ffmpeg is used in its LGPL build, as separate files.

## Not used

To avoid wrong guesses: there is no Electron, Tauri, React, web server, cloud service, account system or analytics.

---
Previous: [System overview](system-overview.md) · [All documents](../README.md) · Next: [Directory structure](directory-structure.md)
