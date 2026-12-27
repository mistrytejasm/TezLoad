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

## In progress (all at the same time, in separate folders)
- `tezload/ui` (Phase 2, E6, E9, E10) and `packaging` (Phase 6).
- The build runs through all phases without stopping. Checks by hand go to `docs/MANUAL_TESTS.md`.

## Next
- Join the parts, write the end-to-end browser test (`tests/e2e`), review, fix, build the installer,
  then write `README.md` from the finished app.

## Known problems
- ffmpeg updates are refused: its project moved to a new GitHub owner, and a person must approve that
  first (`SOURCES` in `tezload/media/updater.py`).
- The speed limit for all downloads counts for each video separately, so several videos at the same
  time can be faster than the limit.
- After a power cut, a half-finished video can hold damaged data, because yt-dlp does not force its
  files to the disk. The final check of the file catches only some damage.
- The website grabber cannot use a saved proxy login.
- No Windows Sandbox on this PC, so the clean-install test needs a new Windows user account.
- A disk flush can pause all downloads for 0.1 to 0.4 seconds at very high speeds (measured). No
  data risk. Moving writes to a helper thread would fix it, if it ever matters.
- HTTP Digest logins are not supported.
- After an app restart, downloads that need browser cookies must get them from the extension again.

## Git
- Work happens on the `dev` branch: https://github.com/mistrytejasm/TezLoad (private).
