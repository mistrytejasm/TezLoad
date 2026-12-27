# Refresh an expired link

**Status:** Implemented for HTTP and FTP. For videos only a new look-up helps.

## Overview

Many sites give links that are valid for some hours. If such a download stops at 70%, you do not lose the 70%: you give a new link to the same file.

## For the user

1. The download shows that the link has expired, with the button **Give a new link** (Ctrl+L).
2. Open the website again and copy the new link.
3. Paste it. TezLoad checks that it is the same file, and continues.

## Inside

```
  server answers 403, 404 or 410, and bytes are saved
        |
        v
  failed, code "link_expired"
        |
  user gives a new link
        |
        v
  refresh_link: pause --> ask the new link --> same size? same ETag or date?
        |                                          |
        | yes                                      | no
        v                                          v
  store the link, continue at 70%          FileChanged: nothing is mixed
```

**Sequence:** window -> `Engine.refresh_link` -> `DownloadManager.refresh_link` -> probe -> check -> start.

**Data flow:** new link -> size and validators -> comparison with the row in `downloads` -> new `url`; the `segments` stay.

## Source

| Part | File | Name |
|---|---|---|
| Recognise it | `tezload/engine/http_task.py` | `HttpTransfer` |
| Replace | `tezload/core/manager.py` | `DownloadManager.refresh_link` |
| Offer the button | `tezload/ui/controller.py` | `needs_link` |

## In the source

**In the source:** `DownloadManager.refresh_link` in `tezload/core/manager.py`.

1. Is the new link of the same kind (web, FTP, video)? If not, refuse it.
2. Pause the download.
3. If a part is already there, ask the new link for size and version, and compare them with the saved ones.
4. The same file: use the new link and continue. Another file: refuse.

- A saved login moves to the new link only if the server is exactly the same (`origin`).
- The check can take long. Meanwhile the user may do other things, so the state is checked again after taking the lock.

If the original link redirects to a short-lived address (common with cloud storage), TezLoad asks the original link again by itself, without the user.

## Dependencies

None besides the engine.

## Failures

| Situation | Reaction |
|---|---|
| The new link leads to another file | "The file changed on the server"; the progress stays |
| The new link needs cookies | Download it from the browser instead |
| HTTP to FTP | "The new link is a different type of link" |

**Missing:** a new click in the browser creates a new download and does not refresh the old one.

## Build it

Save size and ETag from the first day; without them this feature is impossible. **Common mistake:** trusting the same file name.

**Tests:** `test_a8_refresh_expired_link`, `test_a8_expired_redirect_target_is_renewed_alone`, `test_expired_link_offers_a_new_one`.

---
Previous: [Categories](categories.md) · [All documents](../README.md) · Next: [Checksum](checksum.md)
