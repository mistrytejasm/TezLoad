# Directory structure

```
TezLoad/
|-- tezload/              the app (Python)
|   |-- app.py            starts the window
|   |-- cli.py            the command line, only for developers
|   |-- config.py         where the folders are; Windows or Linux
|   |-- branding.py       name, version, author, extension ID
|   |-- core/             the manager and everything around the downloads
|   |-- engine/           loading bytes: HTTP and FTP
|   |-- media/            videos with yt-dlp and ffmpeg
|   |-- grabber/          searching a website for files
|   |-- storage/          database and saved logins
|   |-- ipc/              the connection to the browser
|   `-- ui/               windows, icons, translations
|-- native_host/host.py   the program that the browser starts
|-- extension/            the browser extension (JavaScript)
|-- packaging/            build of the installer and the .deb
|-- tests/                unit, integration, ui, extension, e2e, live
|-- docs/                 this documentation
|-- pyproject.toml        packages and settings of the tools
`-- LICENSE, PRIVACY.md, CONTRIBUTING.md, README.md
```

`build/`, `dist/`, `tools/` and `.venv/` appear when you work. They are not in Git.

## `tezload/core`: what should happen

| File | Responsibility | Works with |
|---|---|---|
| `models.py` | The data types: `Download`, `Status`, `Queue`, `Settings` ... | Everybody |
| `events.py` | The messages from the engine to the UI | Everybody |
| `api.py` | The list of calls that the UI may make | `service.py`, `ui/bridge.py` |
| `service.py` | Runs the engine on its own thread | `ui/application.py` |
| `engine.py` | The class `Engine`: carries out every call of `api.py` | All of `core` |
| `manager.py` | Owns the downloads and their tasks | `engine/`, `storage/repositories.py` |
| `queues.py`, `scheduler.py` | Order, limits, times | `manager.py` |
| `browser.py` | Answers the messages of the extension | `ipc/protocol.py`, `engine.py` |
| `limiter.py`, `network.py` | Speed limit, and the speed of the whole PC | `manager.py`, `engine.py` |
| `categories.py` | Which folder fits a file | `engine.py` |
| `transfer_list.py` | Export and import of the list | `engine.py` |
| `scan.py`, `power.py`, `startup.py` | Virus scan, sleep and shutdown, start with the PC | `engine.py` |
| `instance.py` | Only one engine for one data folder | `service.py`, `cli.py` |

## `tezload/engine`: how bytes are loaded

| File | Responsibility |
|---|---|
| `net.py` | One HTTP request: redirects, cookies, logins, proxy, clear errors |
| `segments.py` | Which connection loads which bytes |
| `transfer.py` | What HTTP and FTP share: part file, saving, progress, finishing |
| `http_task.py`, `ftp_task.py` | One download over HTTP or FTP |
| `files.py` | Safe names, part files, disk errors, checksums |
| `retry.py`, `errors.py`, `config.py` | Waits, kinds of errors, fixed numbers |

## `tezload/media` and `tezload/grabber`

| File | Responsibility |
|---|---|
| `media/probe.py` | Asks yt-dlp what a page offers |
| `media/formats.py` | Turns the answer into our own types, and errors into readable texts |
| `media/media_task.py` | One video download |
| `media/process.py` | Starts programs, and makes sure that they end |
| `media/tools.py`, `media/updater.py` | Finds the video tools, and updates them |
| `grabber/crawler.py` | Visits the pages of a website |
| `grabber/filters.py` | Finds links in HTML, and understands `robots.txt` |

## `tezload/storage` and `tezload/ipc`

| File | Responsibility |
|---|---|
| `storage/db.py` | Opens the database and updates its tables |
| `storage/repositories.py` | Reads and writes downloads |
| `storage/organising.py` | Reads and writes categories, queues and settings |
| `storage/logins.py` | Saved logins in the password store of the system |
| `ipc/protocol.py` | Which messages are allowed |
| `ipc/framing.py` | Length + JSON: how a message looks as bytes |
| `ipc/pipe_server.py`, `ipc/pipe_client.py` | Both ends of the pipe |
| `ipc/winsec.py`, `ipc/unixsec.py` | Who is on the other end? |
| `ipc/registration.py` | Tells the browsers where the host is |

## `tezload/ui`

| File | Responsibility |
|---|---|
| `application.py` | Starts everything in the right order, and stops it |
| `bridge.py` | Calls to the engine, and events from it |
| `controller.py` | What the window knows, and what it can do. No widgets |
| `model.py`, `table.py` | The list of downloads: data, and how it is drawn |
| `main_window.py`, `sidebar.py`, `details.py` | The main window |
| `add_dialog.py`, `video_dialog.py`, `batch_dialog.py`, `grabber_dialog.py` | Adding downloads |
| `progress_window.py` | The window of one download |
| `queues_dialog.py`, `categories_dialog.py`, `settings_dialog.py`, `wizard.py`, `browser_setup.py`, `questions.py`, `about.py` | The other dialogs |
| `tray.py`, `system.py` | Icon next to the clock; opening files and folders |
| `theme.py`, `art.py`, `widgets.py`, `make_icons.py` | Colours, icons, small building blocks |
| `i18n.py`, `translations/` | Texts in three languages |
| `patterns.py`, `formats.py`, `formatting.py`, `link_list.py` | Links from text, video formats, numbers as text, list of links |

## `extension`

| File | Runs where | Responsibility |
|---|---|---|
| `background.js` | Service worker | Connects browser events to the modules in `lib/` |
| `lib/capture.js` | Service worker | Catches downloads |
| `lib/video.js`, `lib/formats.js`, `lib/media.js` | Service worker | Look-up of videos, list of qualities, noticed streams |
| `lib/links.js`, `lib/cookies.js`, `lib/rules.js` | Service worker | Links of a page, cookies, user's rules |
| `lib/app.js`, `lib/state.js` | Service worker | Messages to the app; what must be remembered |
| `content.js`, `click.js` | Inside web pages | Button on videos; Alt key |
| `popup.*`, `options.*`, `links.*` | Own pages | Small window, options, list of links |

## `packaging`

| File | Responsibility |
|---|---|
| `build.py` | The whole build with one command |
| `fetch_tools.py`, `tools.lock.json` | Video tools in fixed versions, checked with SHA-256 |
| `tezload.spec`, `bundle_rules.py` | Recipe for PyInstaller, and which files are left out |
| `self_check.py` | Lets the finished program test itself |
| `tezload.iss`, `helpers.iss` | Windows installer |
| `linux/deb.py`, `linux/Dockerfile` | Ubuntu package |
| `notices.py`, `licenses/` | Licence texts of the other programs |

The public classes and functions are in [Modules](../07-code-reference/modules.md).

---
Previous: [Technology stack](technology-stack.md) · [All documents](../README.md) · Next: [Application lifecycle](application-lifecycle.md)
