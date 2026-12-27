# Progress

To continue: read this file and `docs/DESIGN.md`, then do the "Next" step.

## Done
- Phase 0: repo, `.venv`, docs, message protocol, shared models and events,
  local test server, empty app window.
- Phase 1: engine features A1 to A11, database, saved logins, command line (`tezload/cli.py`).

- Phase 2, engine side: queues, scheduler, categories, settings, export and import, browser requests
  (`core/engine.py`, `core/service.py`). Contracts: `docs/CONTRACTS.md`, `core/api.py`.
- Phase 3: named pipe, native host, registration (`tezload/ipc`, `native_host`) and the browser
  extension (`extension/`). Tested in Chromium with a stand-in app. The full chain with the real
  host, and real Chrome and Brave, are NOT TESTED yet.
- Phases 4 and 5: videos and audio (`tezload/media`) and the website grabber (`tezload/grabber`).
  Tested with the real yt-dlp, Deno and ffmpeg against a local server, plus one live YouTube test.
- Phase 2, window: `tezload/ui` with all dialogs, tray, light and dark look, English, Hindi and
  Gujarati. End-to-end tests with a real browser, host and app: `tests/e2e`.
- Phase 6: the build of the app and the installer (`packaging/`). Installing is NOT TESTED yet.
- The code review of phases 2 to 6 found 17 problems. All are fixed or written down below.

## Next
- Review of the window code, final build, test of the installer (ask the user first), then
  `docs/USER_GUIDE.md`, `docs/MANUAL_TESTS.md` and `README.md`.

## Known problems
- ffmpeg updates are refused: its project moved to a new GitHub owner, and a person must approve that
  first (`SOURCES` in `tezload/media/updater.py`).
- The speed limit for all downloads counts for each video separately, so several videos at the same
  time can be faster than the limit.
- After a power cut, a half-finished video can hold damaged data, because yt-dlp does not force its
  files to the disk. The final check of the file catches only some damage.
- No Windows Sandbox on this PC, so the clean-install test needs a new Windows user account.
- A disk flush can pause all downloads for 0.1 to 0.4 seconds at very high speeds (measured). No
  data risk. Moving writes to a helper thread would fix it, if it ever matters.
- HTTP Digest logins are not supported.
- After an app restart, downloads that need browser cookies must get them from the extension again.
- An unfinished download from an imported list goes to the user's own folders, not to the folder that
  is written in the list. Another person could have made that list.
- Column widths and the window size are not remembered.
- The test installer still adds an entry to the real list of installed apps.

## Git
- Work happens on the `dev` branch: https://github.com/mistrytejasm/TezLoad (private).
