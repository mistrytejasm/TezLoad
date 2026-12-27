# Logins and proxy

**Status:** Implemented for HTTP Basic, FTP and proxy logins. Digest logins: not implemented.

## Overview

Some servers want a user name and a password, and some networks need a proxy. TezLoad can remember both, but passwords never go into its own database.

## For the user

- **One download:** user name and password under **More options**. "Remember this login" keeps it.
- **A site:** Settings > Saved logins.
- **Proxy:** Settings > Network. Same as the system, or your own: `http://host:port`, `https://...`, `socks5://...`.

Sites with their own login page (a form) work through the browser: the extension hands over the cookies.

## Inside

```
  request for https://files.example.com/a.zip
        |
        v
  login typed for this download? -- yes --> use it
        | no
        v
  find_login("https://files.example.com:443")
        |
        v
  Windows Credential Manager / keyring on Ubuntu
        |
        v
  header Authorization, only for exactly this origin
```

**Sequence:** window -> `Engine.save_login` -> helper thread -> keyring. For a download: `DownloadManager._env` -> `find_login` -> `HttpSession`.

**Data flow:** password -> password store of the system. Address without the password -> `settings` in the database.

## Source

| Part | File | Name |
|---|---|---|
| Store | `tezload/storage/logins.py` | `save_login`, `find_login`, `delete_login` |
| Checks | `tezload/core/engine.py` | `Engine.save_login`, `_keep_proxy_login` |
| Use | `tezload/engine/net.py` | `HttpSession` |

## In the source

**In the source:** `Engine._keep_proxy_login` in `tezload/core/engine.py`.

It accepts addresses with `http`, `https`, `socks5` and `socks5h`, and refuses all others.

People often paste a proxy with the password inside. The function takes it out, stores it in the safe place, and returns only the address. The error is raised `from None`, so the password cannot appear in a technical message.

**Origin** means scheme + host + port. A password for `https://example.com` is not sent to `http://example.com`, where everybody on the way could read it.

## Dependencies

keyring: the same code for Windows and Ubuntu. Without it you would call each system's API yourself.

## Failures

| Situation | Reaction |
|---|---|
| Wrong login | "auth" error with a clear text; not tried again and again |
| Ubuntu without a keyring | Saving is refused; downloads work without saved logins |
| Wrong proxy login | An error that names the proxy, not the site |
| FTP and a proxy | Refused; TezLoad does not go around the proxy silently |

**Missing:** Digest and NTLM logins, client certificates, a proxy for single sites.

## Build it

Begin with a login in memory, then add keyring. **Common mistakes:** saving passwords "encrypted" with a key that lies next to them; sending the header along after a redirect.

**Tests:** `test_a10_*`, `test_logins_and_cookies_stay_with_their_site`, `test_saved_logins`.

---
Previous: [Checksum](checksum.md) · [All documents](../README.md) · Next: [FTP downloads](ftp-downloads.md)
