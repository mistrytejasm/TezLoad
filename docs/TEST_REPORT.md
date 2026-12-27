# Test report

`PASS` is written only after the test was run and seen to pass.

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
| B1 | Categories | NOT TESTED | Not built yet |
| B2 | Queues | NOT TESTED | Not built yet |
| B3 | Scheduler | NOT TESTED | Not built yet |
| B4 | When finished | NOT TESTED | Not built yet |
| B5 | Batch download | NOT TESTED | Not built yet |
| B6 | Duplicates | NOT TESTED | Not built yet |
| B7 | Search, sort, history | NOT TESTED | Not built yet |
| B8 | Import and export | NOT TESTED | Not built yet |
| C1 | Catch downloads | NOT TESTED | Not built yet |
| C2 | Right-click menu | NOT TESTED | Not built yet |
| C3 | Download all links | NOT TESTED | Not built yet |
| C4 | Selected links | NOT TESTED | Not built yet |
| C5 | Floating video button | NOT TESTED | Not built yet |
| C6 | Media detection | NOT TESTED | Not built yet |
| C7 | Site and type rules | NOT TESTED | Not built yet |
| C8 | Bypass key | NOT TESTED | Not built yet |
| C9 | Private windows | NOT TESTED | Not built yet |
| D1 | List all qualities | NOT TESTED | Not built yet |
| D2 | Video quality | NOT TESTED | Not built yet |
| D3 | Join video and audio | NOT TESTED | Not built yet |
| D4 | Audio only | NOT TESTED | Not built yet |
| D5 | Subtitles, thumbnail, tags | NOT TESTED | Not built yet |
| D6 | Playlists | NOT TESTED | Not built yet |
| D7 | Tool updates | NOT TESTED | Not built yet |
| D8 | Protected video | NOT TESTED | Not built yet |
| E1 | Main window: list, category sidebar, toolbar, details panel with live segment view and speed graph | NOT TESTED | Not built yet |
| E2 | Add URL dialog: name, size, folder, category, "start now" or "later" | NOT TESTED | Not built yet |
| E3 | System tray, notifications, start with Windows (off by default), single instance | NOT TESTED | Not built yet |
| E4 | Clipboard watching (off by default) | NOT TESTED | Not built yet |
| E5 | Light, dark and system theme; correct at 100% to 200% scaling | NOT TESTED | Not built yet |
| E6 | Languages: English, Hindi, Gujarati, in translation files | NOT TESTED | Not built yet |
| E7 | Website grabber: start URL, depth, file types, same-site rule, delay, respects `robots.txt`, stop button | NOT TESTED | Not built yet |
| E8 | Virus scan after download with Microsoft Defender (optional) | NOT TESTED | Not built yet |
| E9 | First-run wizard: folder, theme, extension setup with a live "Connected" check | NOT TESTED | Not built yet |
| E10 | Keyboard use and screen reader names | NOT TESTED | Not built yet |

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
