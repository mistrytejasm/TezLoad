# Technical review

A look at TezLoad 0.1.0 as an experienced developer would do it. **Nothing on this page is built.** These are recommendations.

## What is good

- The order "flush, then save the position", and tests that prove it.
- The browser keeps every download that TezLoad does not clearly accept.
- Clear borders: the engine works without a window.
- Secrets are kept away from database, log and command line.
- The tests use real servers, real tools and real files.

## Overview

| No. | Recommendation | Priority | Effort |
|---|---|---|---|
| 1 | Move the fixed ffmpeg version before it is deleted | 1 | Small |
| 2 | A log file for the app | 1 | Small |
| 3 | A private way to report security problems | 1 | Small |
| 4 | Run the tests automatically (CI) | 2 | Medium |
| 5 | Write to the disk outside of the engine thread | 2 | Medium |
| 6 | Tell users about a new version | 2 | Medium |
| 7 | Backup and repair of the database | 2 | Medium |
| 8 | One speed limit for all videos together | 3 | Medium |
| 9 | Split `MainWindow` and `Engine` | 3 | Medium |
| 10 | Remove the unused command classes | 3 | Small |
| 11 | Sign the installer | 3 | Money |
| 12 | Choose the number of connections by itself | 4 | Large |
| 13 | Remember window size and columns | 4 | Small |

**Priority 1:** critical. **2:** important for reliability. **3:** easier to maintain and extend. **4:** nice to have.

## Priority 1

### 1. ffmpeg version

- **Situation:** `packaging/tools.lock.json` names a daily build of 2026-12-26.
- **Problem:** the project deletes daily builds after 14 days, so around **2027-01-09**. Then a fresh copy cannot be built any more. Installed programs are not affected.
- **Solution:** the last build of a month is kept for two years. When `autobuild-2026-12-31` exists, enter its address, size, SHA-256, folder and version, for Windows and Linux.
- **Architecture change:** none. **Benefit:** builds work until the end of 2028. **Trade-off:** none, but the project has a new owner, so a person must check it first.

### 2. Log file

- **Situation:** messages go through `logging`, but the installed app has no place for them. Only the host writes `logs/host.log`.
- **Problem:** when a user reports "something went wrong", nobody can find out what.
- **Solution:** a file with a maximum size in `logs/`, set up in `application.run`. Set the loggers of httpx to WARNING, because it logs full links.
- **Architecture change:** none. **Benefit:** errors can be repaired. **Trade-off:** each new log line must be checked for private data; a test can search the log for links.

### 3. Security contact

- **Situation:** only public issues are named.
- **Problem:** somebody who finds a hole must either publish it or stay silent.
- **Solution:** switch on private reports on GitHub and add a `SECURITY.md`.
- **Architecture change:** none. **Benefit:** time to repair before others know. **Trade-off:** somebody must answer.

## Priority 2

### 4. Continuous integration

- **Situation:** tests run only on the developer's PC.
- **Problem:** a pull request can break Ubuntu without anybody noticing.
- **Solution:** GitHub Actions with ruff, unit, UI and Node tests on Windows and Ubuntu for each pull request; the slow ones once a night.
- **Architecture change:** none. **Benefit:** trust in changes. **Trade-off:** tests that measure time may fail on slow machines and must be marked.

### 5. Disk work

- **Situation:** `PartFile.write_at` runs on the engine thread. `fsync` is in a helper thread, but it can hold up the next write.
- **Problem:** at high speeds or with a slow USB drive, all downloads wait 0.1 to 0.4 seconds.
- **Solution:** one writer thread for each download with a short line.

```
  today:   network --> engine thread --> write
  later:   network --> engine thread --> [ line, at most 8 MB ] --> writer thread --> write
                             ^                  | full
                             +---- waits -------+
```

- **Architecture change:** the position may move only after the write. **Benefit:** even speed. **Trade-off:** more complicated, more memory. Measure first whether it is worth it.

### 6. News about updates

- **Situation:** TezLoad does not look for new versions.
- **Problem:** security fixes do not reach the users.
- **Solution:** a button "Check for updates", later a weekly check that the user must switch on.
- **Architecture change:** the updater already has most parts. **Benefit:** fewer old versions. **Trade-off:** a request to GitHub shows the IP address, so it must be the user's choice.

### 7. Database

- **Situation:** if `tezload.db` is damaged, the app does not start.
- **Problem:** the user loses the list and must delete a file by hand.
- **Solution:** a copy with SQLite's backup function once a day; if opening fails, offer the copy.
- **Architecture change:** small, in `storage/db.py`. **Benefit:** recovery without knowledge. **Trade-off:** a little more space; the list may be a day old.

## Priority 3

### 8. Limit for videos

- **Situation:** each yt-dlp gets the full limit.
- **Problem:** three videos use three times the limit.
- **Solution:** divide the limit by the number of running videos and restart yt-dlp when it changes much; or run the videos through a small local proxy with the token bucket.
- **Architecture change:** none or medium. **Benefit:** the setting means what it says. **Trade-off:** restarts cost time; a proxy is a new part with its own risks.

### 9. Large classes

- **Situation:** `ui/main_window.py` has more than 1000 lines, `core/engine.py` about 750.
- **Problem:** changes disturb each other, and new developers need long to find things.
- **Solution:** take out the questions of `MainWindow` (`_queue_question` and friends) and the parts of `Engine` for lists, settings and videos.
- **Architecture change:** the call list in `api.py` stays the same. **Benefit:** easier to read. **Trade-off:** no user sees any of it; do it step by step.

### 10. Two ways for commands

- **Situation:** `AddDownload` and others exist, but only tests use them.
- **Problem:** two ways to do one thing confuse readers.
- **Solution:** let the tests call the methods directly and delete the classes and `handle`.
- **Benefit:** less code. **Trade-off:** many tests must be changed.

### 11. Signature

- **Situation and problem:** SmartScreen warns, and people learn to ignore warnings.
- **Solution:** a code signing certificate. **Benefit:** trust. **Trade-off:** costs every year, and the key must be kept safe.

## Priority 4

- **12. Connections by themselves:** begin with 4 and add more only while the speed grows. Fewer refusals by servers, but hard to test.
- **13. Window:** save size and columns with `saveGeometry`. Small, and users notice it at once.

## Suggested order

```
  1, 2, 3   this week
     |
     v
  4         then every later change is safer
     |
     v
  5, 6, 7   with measurements
     |
     v
  8 to 13   when there is time
```

---
Previous: [Release process](../10-deployment-and-release/release-process.md) · [All documents](../README.md) · Next: [Known limitations](known-limitations.md)
