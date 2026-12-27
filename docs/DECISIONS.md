# Decisions and checked facts

Checked on 2026-12-27.

## Section 3.3 facts
| Claim | Result | Source |
|---|---|---|
| YouTube needs a JavaScript runtime | Confirmed. Deno is recommended, minimum 2.3.0. `--js-runtimes deno:PATH` is valid | yt-dlp wiki, EJS |
| Official yt-dlp executables need no extra EJS download | Confirmed by the `--remote-components` help text | yt-dlp README |
| Host to browser message limit is 1 MB | Confirmed. Browser to host is 64 MiB; we set our own 8 MiB limit | Chrome native messaging docs |
| `allowed_origins` cannot use wildcards | Confirmed | Chrome native messaging docs |
| Chrome per-user registry key | Confirmed | Chrome native messaging docs |
| Service workers stop when idle | Confirmed: after 30 seconds of inactivity, and globals are lost | Chrome service worker lifecycle docs |
| Installer cannot silently install the extension | NOT CONFIRMED yet: the page fetched did not show the text. We follow the spec's safe route ("Load unpacked") anyway | Recheck in Phase 3 |
| Brave reads Chrome's host key | NOT TESTED. Test in Phase 3 | - |
| Edge registry key | NOT CHECKED yet. Check in Phase 3 | - |
| HTTP/2 shares one connection | Design rule: the client is created with `http2=False` | httpx default is HTTP/1.1 |

## Found while testing
- httpx drops a hand-written `Cookie` header on redirects. The engine must use a cookie jar with
  the right domains, which also stops cookies from leaking to other sites.

## Choices
1. **Project folder** is `D:\AI_Projects\Tezload`. The package is still named `tezload`.
2. **Python 3.12** in `.venv`. The machine's default `py` is 3.14, so always use the `.venv` path.
3. **PySide6-Essentials** instead of full PySide6: smaller, and has all the Qt modules we need.
4. **Test server** uses only the standard library, so it does not share bugs with httpx.
5. **Tools**: the user approved yt-dlp, Deno, ffmpeg (project folder) and Inno Setup (per user) on 2026-12-27.
6. **Windows Sandbox** is not on this PC. The clean-install test needs a new Windows user account,
   otherwise it is `NOT TESTED`.
