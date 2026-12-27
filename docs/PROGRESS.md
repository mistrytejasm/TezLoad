# Progress

To continue: read this file and `docs/DESIGN.md`, then do the "Next" step.

## Done
- Phase 0: repo, `.venv`, docs, message protocol, shared models and events,
  local test server, empty app window.
- Phase 1: engine features A1 to A11, database, saved logins, command line (`tezload/cli.py`).

- Phase 2, engine side: queues, scheduler, categories, settings, export and import, browser requests
  (`core/engine.py`, `core/service.py`). Contracts: `docs/CONTRACTS.md`, `core/api.py`.
- Phase 3: named pipe, native host, registration (`tezload/ipc`, `native_host`) and the browser
  extension (`extension/`). Tested in Chromium, also the full chain with the real host and app.
  Real Chrome and Brave are NOT TESTED yet.
- Phases 4 and 5: videos and audio (`tezload/media`) and the website grabber (`tezload/grabber`).
  Tested with the real yt-dlp, Deno and ffmpeg against a local server, plus one live YouTube test.
- Phase 2, window: `tezload/ui` with all dialogs, tray, light and dark look, English, Hindi and
  Gujarati. End-to-end tests with a real browser, host and app: `tests/e2e`.
- Phase 6: the build of the app and the installer (`packaging/`). Installing and
  uninstalling work.
- The code review of phases 2 to 6 found 17 problems. All are fixed or written down below.
- The review of the window code found 13 problems. All are fixed, each with a test
  (`tests/ui/test_window_review.py`).
- `README.md`, `docs/USER_GUIDE.md`, `docs/MANUAL_TESTS.md` and `docs/TEST_REPORT.md`.

- Network speed: the bottom bar and the details show what the whole PC downloads now, next to the
  speed of the file (`tezload/core/network.py`).
- Videos in the browser: the look-up starts when the video starts, its result is kept for 25 minutes,
  every quality shows its size, and the app asks before it downloads, like for files.
- A window for each download that the user starts (`tezload/ui/progress_window.py`), with an own
  switch in the settings. **Remove all**, with the choice to delete the finished files too.
- README for new users, a form for problems, and the way to send a fix.
- Ubuntu (branch `feature/ubuntu`): the same code runs on Windows and Ubuntu, and `packaging/linux`
  builds a `.deb` in Docker. Results: `docs/TEST_REPORT.md`.

## Next
- Try the `.deb` on a real Ubuntu desktop with real Chrome and Brave. Only Docker was used so far.
- Run `python -m tests.endurance 120` again. The log of the run on 2026-12-27 was lost, so its result
  is not known.
- The installer was run on the laptop: install, launch, download, pause, resume and video work.
  Uninstalling works with the test installer. The user keeps TezLoad installed and uses it.
- The checks in `docs/MANUAL_TESTS.md`, first of all real Chrome and Brave.

## Known problems
- Ubuntu: browsers from Snap or Flatpak cannot connect. There is no virus scan. The tray icon needs
  the AppIndicator extension. The app uses X11 (XWayland on a Wayland desktop).
- ffmpeg updates are refused: its project moved to a new GitHub owner, and a person must approve that
  first. On 2026-12-27 the user decided to keep them blocked (`SOURCES` in `tezload/media/updater.py`).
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
- If a Windows shutdown is stopped by another program, TezLoad is already closed. Nothing is lost.
- An open list of links from a page does not stop the countdown to a shutdown.
- Column widths and the window size are not remembered.
- The test installer still adds an entry to the real list of installed apps.

## The phases in one picture

```
  0 repo --> 1 engine --> 2 queues + window --> 3 browser
                                                   |
  release <-- 6 installer <-- 4 + 5 videos, grabber
     |
     v
  Ubuntu --> documentation
```

## Git
- Work happens on the `dev` branch: https://github.com/mistrytejasm/TezLoad (public since
  2026-12-27, release v0.1.0, PolyForm Noncommercial licence).
