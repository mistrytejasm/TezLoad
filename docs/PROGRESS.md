# Progress

To continue: read this file and `docs/DESIGN.md`, then do the "Next" step.

## Done
- Phase 0: repo, `.venv`, docs, message protocol, shared models and events,
  local test server, empty app window.
- Phase 1: engine features A1 to A11, database, saved logins, command line (`tezload/cli.py`).

## In progress
- Nothing.

## Next
- Phase 2: main window, dialogs, B1 to B8, E1 to E5. The database already exists. The manager starts
  downloads at once for now; queues (B2) must limit how many run together.

## Known problems
- HLS and DASH test media are not generated yet. They need ffmpeg, which arrives in Phase 4.
  The test server can already serve such folders.
- Brave and Edge native host registry keys still need checking in Phase 3.
- No Windows Sandbox on this PC, so the clean-install test needs a new Windows user account.
- A disk flush can pause all downloads for 0.1 to 0.4 seconds at very high speeds (measured). No
  data risk. Moving writes to a helper thread would fix it, if it ever matters.
- FTPS is built but NOT TESTED. HTTP Digest logins are not supported.
- After an app restart, downloads that need browser cookies must get them from the extension again.

## Git
- Work happens on the `dev` branch: https://github.com/mistrytejasm/TezLoad (private).
