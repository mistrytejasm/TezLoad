# Security

What could an attacker try, what does TezLoad do, and what is still weak?

## Who can send us something bad?

```
  website ---------> extension ----> host ----> app ----> disk
  file server ----------------------------------^
  imported list, text file ---------------------^
  tool releases --------------------------------^
  another user of the PC -----------> pipe -----^
```

Everything that comes over these arrows is untrusted.

## Attacks and protections

| Attack | Example | Protection | Where |
|---|---|---|---|
| Path traversal | A server names a file `../../Startup/x.bat` | Only the last part of a name is used | `files.clean_name` |
| Command injection | A link with `; del *` | Lists of arguments, never a shell | `media/process.py` |
| Option injection | A "link" `--exec=...` | `--` before the address | `media/probe.py` |
| SQL injection | A file name with `'); DROP TABLE` | `?` in every statement | `storage/` |
| Script in a page (XSS) | A video title with `<script>` | `textContent`, never HTML | `extension/content.js` |
| Stealing cookies | A redirect to another site | A cookie goes only to its own site | `engine/net.py` |
| Man in the middle | A false server | Certificates are always checked | `net.tls_context` |
| A foreign program at the pipe | Another user opens our name first | Both sides check who the other one is | `ipc/winsec.py`, `ipc/unixsec.py` |
| Endless answers | A page of 10 GB | Limits for size, count and time | Grabber, updater, framing |
| Disguised names | `photo[mark]gpj.exe` looks like `.jpg` | The marks are removed | `files.clean_name` |
| False tool | A changed yt-dlp | SHA-256, fixed owner, trial start | `media/updater.py`, `packaging/fetch_tools.py` |

## Secrets

| Secret | Where it is | Where it never is |
|---|---|---|
| Saved passwords | Password store of the system | Database, log, command line |
| Cookies | Memory; for a video a private file while it loads | Database, log, export |
| Links | Database, export | Log |

## Do not contact the inner network?

**SSRF** means: somebody makes a server ask for addresses inside its own network. For a server that is a serious hole. TezLoad runs on your PC and loads what *you* choose, also from your own router or NAS. So inner addresses are allowed. The grabber stays on the
start website by default.

## Permissions

- TezLoad runs without admin rights and is installed for one user.
- The extension has wide permissions: all websites, cookies, downloads. They are needed, but a mistake in the extension would be serious. So it accepts only a short list of messages from pages, and checks who sent them.

## Known weak points

| Weakness | Risk | Possible solution |
|---|---|---|
| The installer has no signature | Windows warns; users learn to ignore warnings | A code signing certificate |
| Links are stored as normal text | Who can read your files can read secret keys in them | Encrypt with the system's key store |
| Tool and checksum come from the same project page | A stolen account could publish both | Check signatures where the project offers them |
| ffmpeg cannot be updated from inside the app | A security fix needs a new TezLoad | Check the new owner, then change one line |
| No notice about a new version of TezLoad | People stay on an old version | A check on request |
| FTP and HTTP links are not encrypted | Others on the way can read and change the file | Show a warning; use a checksum |
| No outside security review | Unknown problems | Ask for one before a large release |

## If you find a hole

Issues on GitHub are public, so do not write details there. The project has no documented private way yet. Open an issue that only says that you
found a security problem, and ask how to send the details.

---
Previous: [Reliability and recovery](reliability-and-recovery.md) · [All documents](../README.md) · Next: [Performance](performance.md)
