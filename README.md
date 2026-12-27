# TezLoad

A free download manager for Windows and Ubuntu, with an extension for Chrome and Brave. It loads files, videos and music with several connections, and it continues where it stopped.

![The main window of TezLoad with sample downloads](docs/images/main.png)

**Status:** version 0.1.0. Windows: released. Ubuntu: beta. No ads, no tracking, no account.

[Install](#install) · [Use](#use) · [Problems](#common-problems) · [Development](#development) · [Documentation](docs/README.md) · [Contribute](#contribute) · [Licence](#licence-and-legal-use)

## What it is for

A browser loads a file with one connection, and after a problem you often start again from zero. TezLoad cuts the file into parts, saves its position every second, and goes on after a pause, a crash or a restart of the PC.

## Features

All of these are implemented. Each has its own [guide](docs/README.md#04-feature-guides).

- Up to 32 connections for one file, pause and resume, HTTP and FTP
- Takes over downloads from the browser, after asking you
- Videos in the quality you choose, or only the sound (MP3, M4A, FLAC, WAV)
- Queues, schedule, speed limit, and "shut down when finished"
- Many links at once, all links of a page, and a website grabber
- Folders by file type, checksums, and a Defender scan on Windows
- English, Hindi and Gujarati, light and dark

**It does not** break copy protection (DRM), paywalls or logins.

| | |
|---|---|
| ![The window of one download](docs/images/progress.png) | ![Choosing the quality of a video](docs/images/video.png) |

## How it works

```
  Chrome / Brave                     TezLoad on your PC
  +-----------+   +-------------+   +--------------------------------+
  | extension |-->| tezload-host|-->| window (Qt)                    |
  +-----------+   +-------------+   |    |  ^                        |
                   only inside      |    v  | events                 |
                   your PC          | engine: queues, HTTP, FTP      |--> internet
                                    |    |         |                 |
                                    |    v         v                 |
                                    | SQLite    yt-dlp, ffmpeg       |
                                    +--------------------------------+
```

There is no TezLoad server. More: [System overview](docs/02-architecture/system-overview.md).

**Built with:** Python 3.12, PySide6 (Qt), httpx, asyncio, SQLite, yt-dlp, Deno, ffmpeg, JavaScript (Manifest V3), PyInstaller, Inno Setup. Why these? See the [technology stack](docs/02-architecture/technology-stack.md).

## Install

You need 64-bit Windows 10 (1809 or newer), Windows 11, or 64-bit Ubuntu 22.04 or newer, and about 400 MB of space on Windows or 600 MB on Ubuntu. Python is not needed.

**Windows**
1. Download `TezLoad-Setup.exe` from the [Releases page](https://github.com/mistrytejasm/TezLoad/releases), from the version marked **Latest**, and start it.
2. Windows may warn, because the installer has no paid signature. If you got the file from this page, click **More info**, then **Run anyway**.

<a id="21-ubuntu"></a>

**Ubuntu**
1. Download the file that ends in `_amd64.deb` from the [Releases page](https://github.com/mistrytejasm/TezLoad/releases). It is in the version with `ubuntu` in its name, marked **Pre-release**.
2. Run in its folder: `sudo apt install ./tezload_*_amd64.deb`

<a id="4-add-the-extension-in-chrome"></a><a id="5-add-the-extension-in-brave"></a>

**Extension for Chrome or Brave**
1. In TezLoad, open **Tools > Connect a browser** and choose your browser.
2. Open `chrome://extensions` or `brave://extensions`, and turn on **Developer mode**.
3. Press **Load unpacked** and choose the folder that TezLoad shows.
4. Press the TezLoad button in the browser. It must say **"Connected to TezLoad"**.

On Ubuntu, browsers from Snap or Flatpak cannot connect. Updating and uninstalling: [Installation](docs/01-getting-started/installation.md).

## Use

| You want to | Do this |
|---|---|
| Download from a page | Click the download as always. TezLoad asks for name and folder |
| Download a link | **Add link** (Ctrl+N) |
| Download a video | **Get video** (Ctrl+Shift+V), or the button on the video |
| Leave a file to the browser | Hold **Alt** while you click |
| Pause and go on | **Pause** (Ctrl+P) and **Resume** (Ctrl+R) |

More: [First run](docs/01-getting-started/first-run.md) and [User guide](docs/USER_GUIDE.md).

<a id="15-common-problems"></a>

## Common problems

| Problem | What to do |
|---|---|
| The extension is not connected | Start TezLoad. Then **Tools > Connect a browser > Repair browser connection**, and restart the browser |
| A video is not found | **Tools > Settings > Video tools**: update `yt-dlp` |
| "The link has expired" | Copy a new link and press **Give a new link** |
| The download is slow | Remove the speed limit. Often the server is the limit |
| The server refuses | Use 1 or 2 connections |

More: [Troubleshooting](docs/troubleshooting.md) and [FAQ](docs/faq.md). Still a problem? Write an [issue](https://github.com/mistrytejasm/TezLoad/issues/new/choose). Never post passwords, cookies or private links.

## Development

You need Git, [uv](https://docs.astral.sh/uv/) and, for the extension tests, Node.js. On Windows, use Git Bash.

```bash
git clone https://github.com/mistrytejasm/TezLoad.git
cd TezLoad
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --group dev
.venv/Scripts/python.exe packaging/fetch_tools.py        # yt-dlp, Deno, ffmpeg
mkdir -p tools/bin && cp build/tools/* tools/bin/        # here the app and the tests look for them

# Run. TEZLOAD_HOME keeps the list and settings away from an installed TezLoad
export TEZLOAD_HOME="$PWD/build/home"
.venv/Scripts/python.exe -m tezload.app

# Test
export PLAYWRIGHT_BROWSERS_PATH="$PWD/tools/browsers"    # needed in every new terminal
.venv/Scripts/python.exe -m playwright install chromium
.venv/Scripts/python.exe -m ruff check .
.venv/Scripts/python.exe -m pytest -q -rs
node --test tests/extension/*.mjs

# Build dist/TezLoad-Setup.exe
.venv/Scripts/python.exe packaging/build.py
```

**Ubuntu package**, with Docker on any system:

```bash
export MSYS_NO_PATHCONV=1    # only in Git Bash on Windows
docker build -t tezload-ubuntu -f packaging/linux/Dockerfile .
docker run --rm --init -v "$PWD:/work" tezload-ubuntu python packaging/build.py
```

A copy that was used for tests may be connected to Chromium: read [Running tests](docs/08-testing/running-tests.md) first. Details: [Development setup](docs/01-getting-started/development-setup.md), [Build and packaging](docs/10-deployment-and-release/build-and-packaging.md).

## Project structure

| Folder | What is in it |
|---|---|
| `tezload/core` | Manager, queues, schedule, settings, events |
| `tezload/engine` | HTTP and FTP downloads, parts, files |
| `tezload/media`, `tezload/grabber` | Videos, and the website grabber |
| `tezload/storage`, `tezload/ipc` | Database, saved logins, connection to the browser |
| `tezload/ui` | Windows and translations |
| `native_host`, `extension` | The two parts on the side of the browser |
| `packaging` | Installers |
| `tests` | Tests. They use only local servers |
| `docs` | Documentation |

## Documentation

| Read this | To learn |
|---|---|
| [Step-by-step guide](docs/01-getting-started/step-by-step-guide.md) | Everything on one page, with drawings. Start here |
| [All documents](docs/README.md) | The complete list |
| [Architecture](docs/02-architecture/system-overview.md) | How the parts work together |
| [Download engine](docs/03-core-components/download-engine.md) | How a file is loaded in parts |
| [System design](docs/README.md#05-system-design) | The ideas behind it, for beginners |
| [Build from scratch](docs/09-build-from-scratch/README.md) | How to make your own download manager in 12 steps |
| [Glossary](docs/glossary.md) | Technical words in simple English |

## Limits and plans

- The installer is not signed, and TezLoad does not look for its own updates.
- Tested in Chromium. Real Chrome, real Brave and a real Ubuntu desktop are NOT TESTED yet.
- No Firefox, no macOS, no phones.

All limits: [Known limitations](docs/11-improvements/known-limitations.md). Ideas for later, without a promise: [Roadmap](docs/11-improvements/future-roadmap.md). Test results: [Test report](docs/TEST_REPORT.md).

<a id="19-send-a-fix"></a>

## Contribute

1. For anything bigger than a small fix, write an [issue](https://github.com/mistrytejasm/TezLoad/issues) first.
2. Fork the project, and make a branch from `dev`.
3. Change only what is needed, and add a test that fails without your change.
4. Run the checks above, and open a pull request to `dev`.

TejasH MistrY reviews every change. Please read [CONTRIBUTING.md](CONTRIBUTING.md) first: it says which rights you give for your change.

## Licence and legal use

Copyright (c) 2026 TejasH MistrY. TezLoad is under the [PolyForm Noncommercial License 1.0.0](LICENSE). You may use, change and share it for free for noncommercial purposes. For selling it or using it in a business, ask the author first. There is no warranty. The text in `LICENSE` is what counts. This is not an "open source" licence, because it does not allow commercial use.

**You are responsible for what you download.** Download your own files, free and openly licensed works, and what the owner or the law allows. Many websites, including big video sites, forbid downloading in their terms. "Fair use" rules differ between countries and do not make every download legal. This is information, not legal advice.

**Privacy:** TezLoad collects nothing about you. See [PRIVACY.md](PRIVACY.md).

## Acknowledgements

TezLoad stands on the work of others: Python, Qt and PySide6, httpx, yt-dlp, Deno, ffmpeg, PyInstaller, Inno Setup and more. They belong to their authors and keep their own licences, listed in `THIRD_PARTY_NOTICES.txt` in the installation folder.

TezLoad is an independent project. It is not connected with Google, Chrome, Brave, Microsoft or any website.
