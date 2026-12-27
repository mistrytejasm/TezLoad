# Test report

`PASS` is written only after the test was run and seen to pass.

## Installed app (2026-12-27, Windows 11, the real installer)

| Step | Result | Evidence |
|---|---|---|
| Install | PASS | Silent run, exit code 0. A record of registry, services, drivers, tasks and folders before and after shows only the entries of TezLoad. The pages of the installer were not clicked through |
| Launch | PASS | First window after 2.1 seconds, welcome steps finished |
| Download, pause, resume | PASS | 60 MB over 8 connections, paused at 39%. All 8 continued from their saved bytes, SHA-256 matches |
| Video | PASS | Three qualities listed, 432p H.264 with AAC sound saved (ffprobe). Local server |
| Update over the running app | PASS | Silent run, exit code 0, the app closed by itself. The list and the start with Windows stayed |
| Large file from the internet | PASS | Ubuntu, 371 MB over 7 to 8 connections, SHA-256 matches the list of Ubuntu |
| File speed and network speed | PASS | Five readings during that download: "Whole network" was at most 0.2 MB/s away from the counter of Windows |
| Window of one download | PASS | Installed app, 373 MB from Ubuntu: live numbers, 8 parts, Pause and Resume; SHA-256 matches the list of Ubuntu |
| Remove all, with and without the files | PASS | tests/ui/test_progress_window.py. NOT TESTED by hand in the installed app |
| Release 0.1.0 | PASS | Downloaded from GitHub without a login: the same SHA-256 as the tested installer |
| Video from the browser (YouTube) | PASS | Chromium with the installed extension and app. The list was complete 11 seconds after the look-up started, before any click: 40 with sound, 39 without, 17 audio. The app asked first, then saved 144p and 1080p60 (159 MB) with sound (ffprobe) |
| Uninstall | PASS | With the separate test installer (same script, own ID and folders). Program, tools, browser entries and startup entry are gone; settings, a finished and an unfinished download stay |
| Uninstall while TezLoad runs, or with the answer "Yes" | NOT TESTED | The test was silent and the app was closed |
| New Windows user account | NOT TESTED | Needs a second account |

## Ubuntu (2026-12-27, in Docker)

| Step | Result | Evidence |
|---|---|---|
| Python tests | PASS | All groups on Ubuntu 22.04. Tests for Windows parts are skipped. Four timing tests of speed limits and splitting were run alone: next to other tests the PC was too busy for them |
| Extension tests | PASS | 84 tests with Node |
| Install, first window, remove | PASS | Clean Ubuntu 22.04 and 24.04 with a virtual screen. No library is missing. Settings stay after removal |
| Browser click to finished file | PASS | 7 tests with Chromium and the installed `.deb` on 22.04 |
| Update and remove while TezLoad runs | PASS | The app closes by itself, and the database is closed properly |
| A real Ubuntu desktop (tray, notifications, Wayland, keyring, sleep, shutdown) | NOT TESTED | No Ubuntu PC here |
| Real Chrome and Brave on Ubuntu | NOT TESTED | Only Chromium was used |

## Documentation audit (2026-12-27)

The steps of the README were run in fresh copies of the project. Details: [DOCUMENTATION_AUDIT.md](DOCUMENTATION_AUDIT.md).

| Step | Result | Evidence |
|---|---|---|
| Prepare and build on Windows | PASS | `TezLoad-Setup.exe`, 124.3 MB, in 4 minutes. This installer was not run |
| Build of the `.deb` in Docker | PASS | 199.2 MB. Installed on Ubuntu 22.04, all parts load, removed |
| All tests on Windows | PASS | Python: 684 passed, 1 skipped (only for Linux). Extension: 84 passed |
| All tests on Ubuntu 22.04 | PASS | Python: 688 passed, 6 skipped (5 only for Windows, 1 needs Microsoft Defender). Extension: 84 passed |
| Tests with the real internet (`-m live`) | NOT TESTED | Not run in this audit |
| Endurance, 2 hours | NOT TESTED | The run did not finish: 243 files in 45 minutes with 50 to 70 MB of memory, then the PC slept |

The four speed tests were run alone, as the last step.

## Features

What a person must check is in [MANUAL_TESTS.md](MANUAL_TESTS.md).

| ID | Feature | Result | Evidence |
|---|---|---|---|
| A1 | Multi-connection download | PASS | 200 MB, 8 connections at once, SHA-256 matches (tests/integration/test_http.py) |
| A2 | Dynamic splitting | PASS | Slow half of the file was split and shared, SHA-256 matches (tests/integration/test_http.py) |
| A3 | Pause and resume | PASS | 10 pauses and resumes, SHA-256 matches; also 25 files paused at random moments (tests/integration/test_http.py) |
| A4 | Crash recovery | PASS | Real process killed 3 times, then continued from saved bytes, SHA-256 matches (test_cli.py); flush-before-save order checked (test_http.py) |
| A5 | No range support | PASS | Completes with one connection and sends a "resume unavailable" event (tests/integration/test_http.py) |
| A6 | File changed on server | PASS | Changed while paused and while running, same and different size: always stops and asks (tests/integration/test_http.py) |
| A7 | Auto retry | PASS | Dropped connections, 429, 503, `Retry-After`, giving up (tests/integration/test_http.py) |
| A8 | Refresh expired link | PASS | New link checked first; wrong files refused; continues without starting again (tests/integration/test_http.py) |
| A9 | Speed limit | PASS | Global, single and shared limits, all within 10% (tests/integration/test_http.py) |
| A10 | FTP, proxy, site logins | PASS | FTP resume and login (test_ftp.py); HTTP and SOCKS5 proxy, site logins (test_http.py). FTPS with resume and certificate check (test_ftp.py). Local servers only |
| A11 | Checksum | PASS | MD5 and SHA-256, right and wrong (tests/integration/test_http.py) |
| B1 | Categories | PASS | .zip, .pdf, .mp3, .mp4, .exe and own categories go to the right folders (test_engine_service.py, test_organising.py) |
| B2 | Queues | PASS | Limit and order respected, stop and continue (test_engine_service.py); order changed by drop (test_model.py). Dragging with a real mouse: by hand |
| B3 | Scheduler | PASS | Weekly, over midnight and one-time, with a fake clock (test_organising.py) |
| B4 | When finished | PASS | 60 second countdown, cancel, waits for other downloads; the PC command is replaced in tests (test_engine_service.py). A real shutdown or sleep: by hand |
| B5 | Batch download | PASS | Patterns, pasted text, text files, preview (test_patterns.py, test_dialogs.py); 1000 links (test_engine_service.py) |
| B6 | Duplicates | PASS | Keep both, replace, continue, skip (test_engine_service.py, test_dialogs.py) |
| B7 | Search, sort, history | PASS | Name, status, category, date; 5000 rows load in 19 ms, sort in 10 ms (test_model.py) |
| B8 | Import and export | PASS | Round trip without passwords and cookies; a list cannot choose foreign folders (test_engine_service.py) |
| C1 | Catch downloads | PASS | Real Chromium, extension, host and app; app closed; catching off; crash and resume (tests/e2e). Real Chrome and Brave: NOT TESTED |
| C2 | Right-click menu | NOT TESTED | The code passes with a stand-in browser (worker.test.mjs). The real menu must be checked by hand |
| C3 | Download all links | PASS | 501 links on a page (tests/extension), and 3 links to finished files (tests/e2e), in real Chromium |
| C4 | Selected links | NOT TESTED | The collecting code passes in tests (links.test.mjs). The real menu must be checked by hand |
| C5 | Floating video button | PASS | Page with two videos, moving, keyboard, hiding for a site, in real Chromium (tests/extension) |
| C6 | Media detection | PASS | HLS, DASH and files are found from their answers, in real Chromium (tests/extension) |
| C7 | Site and type rules | PASS | Allowed and blocked sites, types, minimum size (rules.test.mjs, tests/extension) |
| C8 | Bypass key | PASS | Alt+click keeps the download in the browser (tests/extension, worker.test.mjs) |
| C9 | Private windows | NOT TESTED | Nothing is written to the database, exports or logs (test_engine_service.py, worker.test.mjs). A real private window must be checked by hand |
| D1 | List all qualities | PASS | HLS and DASH lists match exactly (test_media.py); YouTube (tests/live) |
| D2 | Video quality | PASS | 144p, 288p, 432p checked with ffprobe (test_media.py); 144p from YouTube (tests/live); 1080p60 AV1 from YouTube with the installed app. 1440p and higher: NOT TESTED |
| D3 | Join video and audio | PASS | Both streams in the result (test_media.py, tests/e2e) |
| D4 | Audio only | PASS | Original M4A and Opus; MP3, M4A, FLAC, WAV; codec checked with ffprobe (test_media.py) |
| D5 | Subtitles, thumbnail, tags | PASS | Present in the result (test_media.py). WAV files cannot hold a picture |
| D6 | Playlists | PASS | 3 items, one fails, the others finish (test_media.py) |
| D7 | Tool updates | PASS | Update, checksum, broken download, going back (test_updater.py). yt-dlp and Deno also from the real pages. ffmpeg updates are refused until its new project owner is approved |
| D8 | Protected video | PASS | Refused with a clear text (test_media.py, worker.test.mjs) |
| E1 | Main window: list, category sidebar, toolbar, details panel with live segment view and speed graph | PASS | 20 active downloads, longest gap 10 ms, 88 ms in an earlier run (test_main_window.py) |
| E2 | Add URL dialog: name, size, folder, category, "start now" or "later" | PASS | From the dialog to a finished file with the real engine (test_real_engine.py, test_dialogs.py) |
| E3 | System tray, notifications, start with Windows (off by default), single instance | NOT TESTED | Second start, tray code and the startup value pass in tests (test_application.py, test_organising.py). The real tray and notifications must be checked by hand |
| E4 | Clipboard watching (off by default) | PASS | Offers only links to known file types, and only when switched on (test_main_window.py, test_patterns.py) |
| E5 | Light, dark and system theme; correct at 100% to 200% scaling | PASS | Screenshots at 100% and 200%, light and dark, were looked at (tests/ui/screenshots.py). 125% to 175%: NOT TESTED |
| E6 | Languages: English, Hindi, Gujarati, in translation files | PASS | No missing text, switch while running (test_i18n.py, test_main_window.py). A native speaker should still read Hindi and Gujarati |
| E7 | Website grabber: start URL, depth, file types, same-site rule, delay, respects `robots.txt`, stop button | PASS | Depth, types, same site, robots.txt, delay, stop, on a local site (test_grabber.py) |
| E8 | Virus scan after download with Microsoft Defender (optional) | PASS | Real Microsoft Defender with a harmless file; found, clean and missing results (test_engine_service.py) |
| E9 | First-run wizard: folder, theme, extension setup with a live "Connected" check | PASS | All steps with a live "Connected" line (test_dialogs.py). On a real new installation: by hand |
| E10 | Keyboard use and screen reader names | PASS | Every control has a name and can be reached with the keyboard (test_main_window.py). A real screen reader: NOT TESTED |

## How to read the results

```
  Was the test run? --no--> NOT TESTED (with the reason)
        |
       yes
        v
  Did it do what was expected? --no--> FAIL
        |
       yes, and somebody saw it
        v
      PASS
```

## Speed comparison (Phase 1)
Run with `python -m tests.speed` on 2026-12-27. Server and engine were on the same PC, so this shows
how the engine behaves, not real internet speed.

| Connections | Server limits each connection to 2 MB/s | No server limit |
|---|---|---|
| 1 | 1.9 MB/s | 187.8 MB/s |
| 4 | 7.9 MB/s | 186.4 MB/s |
| 8 | 15.6 MB/s | 186.7 MB/s |
| 16 | 29.2 MB/s | 173.4 MB/s |

More connections help only when the server limits each one.
