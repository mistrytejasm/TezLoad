# Configuration

TezLoad has no configuration file. This page lists everything that can be changed, and the fixed numbers.

## Where a value comes from

```
  user changes a setting --> window --> engine --> table "settings"
                                          ^
  start options (--minimized) ------------+
  environment (TEZLOAD_HOME) -------------+    for this start only
                                          |
  fixed numbers in the source ------------+

  extension options --> storage of the browser    (apart from the app)
```

## Settings of the user

Stored as JSON values in the table `settings`. Class `Settings` in `tezload/core/models.py`.

| Name | At first | Meaning |
|---|---|---|
| `download_dir` | `Downloads/TezLoad` | Download folder |
| `theme` | `system` | `system`, `light`, `dark` |
| `language` | `en` | `en`, `hi`, `gu` |
| `max_connections` | 8 | 1 to 32, for new downloads |
| `speed_limit` | none | Bytes per second, for everything |
| `proxy` | none | None: the proxy of the system |
| `start_with_windows` | no | Also used on Ubuntu, despite its name |
| `close_to_tray` | yes | X only hides the window |
| `notifications` | yes | Messages of the system |
| `watch_clipboard` | no | Offer copied links |
| `scan_after_download` | no | Microsoft Defender |
| `capture_enabled` | yes | Main switch for catching downloads |
| `confirm_browser_downloads` | yes | Ask before each one |
| `show_progress` | yes | Window for each download |
| `wizard_done` | no | The welcome steps were shown |

## Settings of the extension

`DEFAULTS` in `extension/lib/rules.js`, stored by the browser:

| Name | At the start | Meaning |
|---|---|---|
| `enabled` | on | Catch downloads |
| `videoButton` | on | Button on videos |
| `videoAhead` | on | Look for the qualities as soon as a video is there |
| `videoSignIn` | off | Send the cookies of the site when looking for qualities |
| `allowSites` | empty | Always take, whatever the type or size |
| `blockSites` | empty | Never take |
| `fileTypes` | empty | Empty means every type |
| `minSizeKB` | 0 | Smaller files stay in the browser |
| `hiddenSites` | empty | No button on videos here |

## Fixed numbers of the engine

**In the source:** `EngineConfig` in `tezload/engine/config.py`.

| Name | Value | Meaning |
|---|---|---|
| `proxy` | empty | Empty means: as in the system |
| `connect_timeout` | 15 s | Wait for a connection |
| `read_timeout` | 30 s | Longest silence |
| `max_retries` | 8 | Failures in a row without any new byte |
| `retry_base` | 1 s | First wait |
| `retry_cap` | 60 s | Longest own wait |
| `longest_server_wait` | 600 s | Give up if the server asks for more |
| `save_interval` | 1 s | Save the position |
| `progress_interval` | 0.25 s | Send the progress |
| `min_split` | 1 MiB | Smallest part |

| Other number | Value | Where |
|---|---|---|
| Redirects | 10 | `engine/net.py` |
| Links at once | 5000 | `ui/patterns.py`, `ipc/protocol.py` |
| Downloads at once in a queue | 3, up to 50 | `core/models.py`, `core/engine.py` |
| Countdown | 60 s | `core/engine.py` |
| Look at the schedules | Every 5 s | `core/engine.py` |
| Look-up of a video | 180 s | `media/probe.py` |
| Late browser message | 3.5 s | `core/browser.py` |
| Message size | 8 MiB in, 1 MiB out | `ipc/protocol.py` |

## Environment variables

An **environment variable** is a named value that a program gets from the outside.

| Name | Used by | Meaning |
|---|---|---|
| `TEZLOAD_HOME` | App, host, tests | Another data folder |
| `TEZLOAD_TOOLS` | App, tests | A folder with the video tools that is used first |
| `PLAYWRIGHT_BROWSERS_PATH` | Tests | Where Chromium is |
| `TEZLOAD_APP` | `tests/e2e` | Test the packed app in this folder |
| `QT_QPA_PLATFORM` | Qt | `offscreen` in tests; on Ubuntu `xcb;wayland` if nothing is set |
| `XDG_DATA_HOME`, `XDG_CONFIG_HOME` | App on Ubuntu | Standard folders of the desktop |

There are no secret keys and no addresses of servers to configure.

## Start options

| Program | Option | Meaning |
|---|---|---|
| App | `--minimized` | Start next to the clock, without a window |
| `packaging/build.py` | `--app-only` | Stop before the installer |
| `packaging/build.py` | `--test-root DIR` | Make a test installer |

## Names in one place

`tezload/branding.py` holds name, version, author, home page, the ID of the extension and the name of the host. The version of the extension is in `extension/manifest.json`.

## Not configurable

There are no feature flags and no special developer mode. Whether the app is packed or runs from the source is found out by `config.is_packaged()`.

---
Previous: [Events and commands](events.md) · [All documents](../README.md) · Next: [Testing strategy](../08-testing/testing-strategy.md)
