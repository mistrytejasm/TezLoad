# Decisions and checked facts

Checked on 2026-12-27.

## Facts about other programs
| Claim | Result | Source |
|---|---|---|
| YouTube needs a JavaScript runtime | Confirmed. Deno is recommended, minimum 2.3.0. `--js-runtimes deno:PATH` is valid | yt-dlp wiki, EJS |
| Official yt-dlp executables need no extra EJS download | Confirmed by the `--remote-components` help text | yt-dlp README |
| Host to browser message limit is 1 MB | Confirmed. Browser to host is 64 MiB; we set our own 8 MiB limit | Chrome native messaging docs |
| `allowed_origins` cannot use wildcards | Confirmed | Chrome native messaging docs |
| Chrome per-user registry key | Confirmed | Chrome native messaging docs |
| Service workers stop when idle | Confirmed: after 30 seconds of inactivity, and globals are lost | Chrome service worker lifecycle docs |
| Installer cannot silently install the extension | NOT CONFIRMED: the page that was opened did not show the text. TezLoad uses the safe way ("Load unpacked"), so nothing depends on it | none |
| Brave reads Chrome's host key | Its source does not change Chromium's lookup. We write its own key too. By hand: `docs/MANUAL_TESTS.md` | Brave source |
| Edge registry key | Confirmed | Microsoft native messaging docs |
| HTTP/2 shares one connection | Design rule: the client is created with `http2=False` | httpx default is HTTP/1.1 |

## How a decision is made here

```
  claim --> look it up in the official source --> confirmed? --> build on it
                                                     |
                                                     no
                                                     v
                                  take the safe way, and write it down here
```

## Found while testing
- httpx drops a hand-written `Cookie` header on redirects. The engine must use a cookie jar with
  the right domains, which also stops cookies from leaking to other sites.

## Choices
1. **The package** is named `tezload`. The project folder can have any name.
2. **Python 3.12** in `.venv`. The default Python of a PC can be another version, so always use the `.venv` path.
3. **PySide6-Essentials** instead of full PySide6: smaller, and has all the Qt modules we need.
4. **Test server** uses only the standard library, so it does not share bugs with httpx.
5. **Tools**: yt-dlp, Deno, ffmpeg and Inno Setup are used inside the project folder. `packaging/build.py`
   unpacks Inno Setup there by itself.
6. **Windows Sandbox** is not on this PC. The clean-install test needs a new Windows user account,
   otherwise it is `NOT TESTED`.
7. **Setting the file size** uses the Windows API on a sparse file. Python's `truncate()` writes every
   zero on Windows: a 3 GB file took about 16 seconds and would have frozen all downloads.
8. **Our own cookie code** (`engine/net.py`): a cookie for exactly `example.com` is not sent to its
   subdomains, and logins are sent only to the exact server they belong to.
9. **Saved logins** belong to one origin, such as `https://example.com:443`.
10. **FTP and proxies**: an FTP link is refused while a proxy is set, so it can never quietly go around it.
11. **Site logins** use HTTP Basic only. Digest logins are not supported.
12. **The database** is part of the engine and not of the window, because crash recovery needs it.
13. **Files without ETag and Last-Modified** can only be compared by size when resuming. Use a checksum
    when that matters.
14. **SQLite uses `synchronous = FULL`**, so a power loss cannot bring back old positions for a new file.
15. **Referrer**: other sites get only the origin (`https://site/`), as in browsers.
16. **Unplugged drive**: resuming fails with a clear message and keeps the progress. If only the folder
    was deleted, the download starts again.
17. **Ubuntu uses the same code.** `config.WINDOWS` chooses the system part, so a fix helps both systems.
18. **The `.deb` is built on Ubuntu 22.04**, because a program built on an old system also runs on newer ones.
19. **A Unix socket** takes the place of the named pipe. Its folder is private, and the user ID of the other
    side is checked.
20. **Tools end with the app** on Ubuntu through a small guard process, as Linux has no job objects.
21. **The Ubuntu settings folder** can be read only by its owner, because the list has links in it.
