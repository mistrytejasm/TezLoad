# Documentation audit

Date: 2026-12-27. Compared with the source at commit `e6cd98b`. Only documents were changed.

"Verified" here means: read in the source, or run and seen. What was not checked is listed under
[Remaining unknowns](#remaining-unknowns).

**Note:** the README was written again after this audit. Where a row below names `README.md`, it means the
older, longer one. Its details are now in the documents listed in [README.md](README.md).

```
  every document --> compare with the source --> right? --yes--> verified
                                                   |
                                                   no
                                                   v
                                  correct the document, test the steps
                                                   |
                                  needs a change of the source? --> left open
```

## Summary

| | |
|---|---|
| Documents audited | 14 |
| Issues found | 48 |
| Corrected | 46 |
| Left, because they need a change of the source | 2 (S1, S2) |
| Build on Windows and Ubuntu with the corrected steps | PASS |
| Tests on Windows and Ubuntu | PASS |

The worst errors were in the developer part of the README: with the old steps, the video tools were not found,
the end-to-end tests could not start, and the Docker build failed in Git Bash. `DESIGN.md` described how
the window talks to the engine in a wrong way, and some resume rules were wrong.

## Documents audited

`README.md`, `PRIVACY.md`, `CONTRIBUTING.md`, `docs/CONTRACTS.md`, `docs/DECISIONS.md`, `docs/DESIGN.md`,
`docs/MANUAL_TESTS.md`, `docs/PROGRESS.md`, `docs/PROTOCOL.md`, `docs/TEST_REPORT.md`, `docs/USER_GUIDE.md`,
and in `.github` the two issue forms and the pull request template.

No error was found in `CONTRIBUTING.md`, the pull request template and the idea form.

## Source areas checked

| Area | How |
|---|---|
| `tezload/core`, `engine`, `storage`, `ipc`, `media`, `grabber`, `native_host`, `cli.py`, `config.py` | Read. The rules, limits and signatures in the documents were compared |
| `extension` | Service worker, `lib`, `click.js`, options and popup read. `content.js`: button, look-up and list. `links.js` and `options.js`: not read line by line |
| `tezload/ui` | Start, bridge, system helpers, menus, shortcuts, settings, questions, "Add" window. The other windows only through their texts |
| `packaging` | Build, tool download, installer, `.deb`, Dockerfile, lock file. `notices.py` and `self_check.py` only by running the build |
| `tests` | File names, skip rules, environment variables, and by running them |
| Links | A script checked every Markdown link, anchor and picture, and the 4 web links |
| Names | A script looked up every file, function and quoted window text of the documents in the source |

## Issues and corrections

### Documented, but not like that in the source

| No. | File | Problem | Correction |
|---|---|---|---|
| 1 | `DESIGN.md` | "The UI sends commands with `call_soon_threadsafe`". Only the tests use the command classes | Now: `EngineService.call`, `run_coroutine_threadsafe` and a Future |
| 2 | `DESIGN.md` | "A `200` answer means the file changed" | A `200` with the same size and ETag is tried again. A table shows all cases |
| 3 | `DESIGN.md` | "Cookies stay in memory", but `PROTOCOL.md` names a file for yt-dlp | The private file is described |
| 4 | `README.md`, `USER_GUIDE.md`, `PROGRESS.md` | "The look-up starts when the video starts" | It starts when the video has loaded, also without playing |
| 5 | `README.md` | The grabber "stays on the same site" | It is a setting, on at the start |
| 6 | `README.md` | "Reads the counter of Windows" | Of the system: Ubuntu has its own way |
| 7 | `CONTRACTS.md` | The pipe name "contains the SID" | It is a SHA-256 value |
| 8 | `CONTRACTS.md` | A browser download is always "held" | Only when the setting "Ask me" is on |
| 9 | `PRIVACY.md` | "The uninstaller can delete all of this" | Not the settings of the extension or an exported list |

### In the source, but not documented

| No. | File | Added |
|---|---|---|
| 10 | `README.md` | Export and import of the list, with a warning about links |
| 11 | `README.md` | Checksum, login and connections for one download |
| 12 | `README.md` | The question about duplicates |
| 13 | `README.md` | Categories, and "Edit download" |
| 14 | `README.md` | All commands of the command line |
| 15 | `README.md` | Environment variables and `--app-only` |
| 16 | `USER_GUIDE.md` | 8 missing shortcuts |
| 17 | `PROTOCOL.md` | Limits of the host and the app, 100 formats per page, only the first video of a playlist |
| 18 | `CONTRACTS.md` | `NetworkSpeed`, `BrowserDownloadStarted`, limits of the pipe |

### Architecture, functions and dependencies

| No. | File | Problem | Correction |
|---|---|---|---|
| 19 | `DESIGN.md` | Only Windows: named pipe and `.exe` | Unix socket and process group added |
| 20 | `DESIGN.md` | Layers without `grabber` and `ipc` | New diagram, from the real imports |
| 21 | `DESIGN.md` | Status flow without several real changes, such as completed to queued | Diagram and full table |
| 22 | `DESIGN.md` | Safe saving was written as true for everything | Videos are different, and this is explained |
| 23 | `DESIGN.md` | Only 7 source files listed | All important files |
| 24 | `CONTRACTS.md` | `probe_media`, `tool_status`, `update_tool`, `register`, `unregister` and `EngineService` without all parameters | Real signatures |
| 25 | `CONTRACTS.md` | Wrong search order of the tool folders, without `active.json` | Real order |
| 26 | `CONTRACTS.md` | Registration only for Windows | Table for both systems |
| 27 | `PROTOCOL.md` | `secure` and `httpOnly` looked required | Marked as optional |
| 28 | `README.md` | "The installer needs Inno Setup 6" | The build gets it by itself |

### Install and build steps

| No. | File | Problem | Correction |
|---|---|---|---|
| 29 | `README.md` | `fetch_tools.py` writes to `build/tools`, but the app and the tests look in `tools/bin`. Seen: "The video tool yt-dlp is missing" | A copy step. Seen: it works |
| 30 | `README.md` | Without `PLAYWRIGHT_BROWSERS_PATH`, all 7 end-to-end tests end with an error (seen) | The variable is exported. Seen: 7 passed |
| 31 | `README.md` | "Repair the connection after the tests". In fact the tests refuse to start while TezLoad is connected to Chromium (seen) | Steps before and after the tests |
| 32 | `README.md` | The Docker command fails in Git Bash, because the path is changed (seen) | `MSYS_NO_PATHCONV=1` |
| 33 | `README.md` | Nothing about `root` files, the size of the image, or sharing a folder with the Windows build | Added |
| 34 | `README.md` | No way to run the tests on Ubuntu | Added |
| 35 | `README.md` | "`TezLoad-Setup.exe` from the newest version". The newest one is for Ubuntu and has no such file | "Marked Latest" |
| 36 | `README.md` | The source used the same list as the installed app, without a warning | `TEZLOAD_HOME` in the steps |
| 37 | `README.md` | Ubuntu: no word about 600 MB, and about what stays after removing | Added |

### Missing flows, errors, diagrams, security and performance

| No. | File | Added |
|---|---|---|
| 38 | `DESIGN.md` | Diagrams: processes, threads, layers, start, status, one file, crash recovery, browser, videos, tool update, database |
| 39 | `DESIGN.md` | Table of errors and retries, with all error codes |
| 40 | `DESIGN.md` | Database tables and migrations, files on the disk |
| 41 | `DESIGN.md` | Security: dangers, protections, and what is not protected |
| 42 | `DESIGN.md` | Performance: threads, limits, measured effects |
| 43 | `PROTOCOL.md` | Diagram of one message, and a table that explains each error code |

### Contradictions and old statements

| No. | File | Problem | Correction |
|---|---|---|---|
| 44 | `USER_GUIDE.md`, `MANUAL_TESTS.md` | Only Windows, but the README also has Ubuntu | Ubuntu steps, and 7 new checks by hand |
| 45 | `PROGRESS.md`, `DECISIONS.md` | "Branch `feature/ubuntu`" (merged), "the log was lost" (it exists, the run did not finish), missing Ubuntu release, "Section 3.3" of a file that is not in the repository | Corrected |
| 46 | `README.md`, `.github/ISSUE_TEMPLATE/problem.yml` | "Help > About TezLoad", but the menu says "About" | Corrected |

No broken Markdown link was found, before or after the changes.

### Left open: these need a change of the source

| No. | Where | Problem |
|---|---|---|
| S1 | `extension/options.html` | The text says "When a video starts". It should say that the video has loaded |
| S2 | `tezload/ui/application.py` | No log file is set up, so errors of the installed Windows app are lost. The documents now say this |

Also important, but not an error in the documents: the pinned ffmpeg build is a daily one. Its project deletes
those after 14 days, so **around 2027-01-09 a build from a fresh clone will probably fail**. The way to fix it is in
[PROGRESS.md](PROGRESS.md#known-problems).

## Build verification

Run in fresh clones of commit `e6cd98b`, with the corrected steps of the README.

| Step | Result | Seen |
|---|---|---|
| Windows: `uv venv`, install, `fetch_tools.py`, `playwright install` | PASS | Real downloads, checksums correct |
| Windows: `packaging/build.py` | PASS | `TezLoad-Setup.exe`, 124.3 MB, 4 minutes. Inno Setup came by itself |
| Windows: run this new installer | NOT TESTED | TezLoad is installed on this PC and stays as it is |
| Docker: `docker build` | PASS | Most steps came from the cache of an earlier build |
| Docker: `packaging/build.py` | PASS | `tezload_0.1.0_amd64.deb`, 199.2 MB, 8 minutes |
| Ubuntu 22.04: install, self-check, remove | PASS | In Docker, without a desktop |

## Test verification

| Group | Windows 11 | Ubuntu 22.04 (Docker) |
|---|---|---|
| Unit and window tests | 394 passed, 1 skipped | 400 passed, 4 skipped |
| Videos | 41 passed | 41 passed |
| Engine service | 75 passed | 74 passed, 1 skipped |
| Other engine tests | 152 passed | 151 passed, 1 skipped |
| Speed tests, run alone | 4 passed | 4 passed |
| Extension in Chromium | 11 passed | 18 passed together with |
| End to end | 7 passed | the 7 end-to-end tests |
| Extension with Node | 84 passed | 84 passed |
| `ruff check` | PASS | PASS |

The Ubuntu tests ran on a copy of the project inside the container. The command of the README, which uses the
folder of the PC, was tried with the unit, video and Node tests.

Every skipped test is only for the other system, or needs Microsoft Defender. In a first try on Ubuntu the video
tests failed, because the tools had been copied without the right to run. That was a mistake of the
audit, not of the project, and the repeated run passed.

## Remaining unknowns

NOT TESTED in this audit:
- Real Chrome and Brave, and what their pages look like now ("three new buttons", "Load unpacked").
- The pages of the Windows installer, SmartScreen, and uninstalling.
- A real Ubuntu desktop: tray, keyring, Wayland, sleep. Also what the entries in the keyring look like.
- The pictures in `docs/images` exist, but they were not compared with the windows of today.
- Hindi and Gujarati texts.
- The facts about other programs in `DECISIONS.md` were not looked up again.
- The results in `TEST_REPORT.md` from before this audit, such as YouTube and the numbers of the speed comparison,
  were not measured again.
- The tests with the real internet, and the endurance run of two hours.

## Completeness

| Topic | State |
|---|---|
| Install and use, Windows | Complete |
| Install and use, Ubuntu | Complete, but not tried on a real desktop |
| Build and test | Complete, every main step was run |
| Architecture and flows | Complete for the main flows. Single windows of the UI are not described |
| Messages and calls | Complete |
| Errors, security, performance | Good. Performance was measured on one PC only |
| Privacy | Complete |

The documents now agree with the source in everything that was checked. They need another look when the source
changes, first of all `DESIGN.md`, `PROTOCOL.md` and `CONTRACTS.md`.
