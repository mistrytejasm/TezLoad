# Add a link

**Status:** Implemented. Also covers duplicates.

## Overview

You paste a link, see what is behind it, and decide where it goes. Without this step you would only find out after the download that the link led to a login page or that the file has a useless name.

![The window "Add a download"](../images/confirm-video.png)

## For the user

1. **Add link** (Ctrl+N), or drop a link onto the list.
2. Paste the link. TezLoad asks the server and shows the size, the name and "Can be paused and resumed".
3. Change name, folder or category if you like. **More options** has connections, checksum, login and queue.
4. **Download now**, or **Add to queue**.

| Special case | What happens |
|---|---|
| The link is already in the list, or the file exists | "Already there": Keep both, Replace the file, Continue the old one, Skip |
| The link leads to a web page | **Look for a video on this page** |
| The server does not answer | You can still add the link |

**Change it later:** pause the download, right-click it and choose **Edit download** for its name, folder, queue, connections or checksum.

## Inside

```
  AddDialog              Engine                      server
     | text changed         |                           |
     | check_link(url) ---->| checked_url               |
     |                      | probe_link -------------->| Range: bytes=0-0
     |                      |<----- 206, size, name ----|
     |                      | describe: category, folder|
     |<---- LinkInfo -------|                           |
     | "Download now"       |                           |
     | check_duplicate ---->| list and disk             |
     |<--- DuplicateInfo ---|                           |
     | add(download) ------>| DownloadManager.add --> SQLite, task starts
     |<---- number ---------|                           |
```

**Data flow:** text -> clean link -> `LinkInfo` -> the user's changes -> `Download` -> row in `downloads`.

## Source

| Part | File | Name | Responsibility |
|---|---|---|---|
| Window | `tezload/ui/add_dialog.py` | `AddDialog.check`, `submit` | Fields, messages |
| Check | `tezload/core/engine.py` | `Engine.check_link`, `describe` | Ask the server, choose the folder |
| Request | `tezload/engine/http_task.py` | `probe_link` | One byte, size, name |
| Duplicates | `tezload/core/engine.py` | `Engine.check_duplicate` | Same link or same file |
| Create | `tezload/core/manager.py` | `DownloadManager.add` | Save and start |

## In the source

**In the source:** `Engine.check_duplicate` in `tezload/core/engine.py`.

It returns two answers: the number of an old download with the same link, and whether the file exists.

Two different questions are asked: is the **link** in the list, and is the **file** on the disk? Looking at the disk can be slow, for example on a network drive, so `asyncio.to_thread` does it in a helper thread. Videos are left
out, because one page can be downloaded in several qualities.

While you type, every change makes the old check useless. `AddDialog` stops it and ignores a late answer. What you have typed yourself (name, folder) is never replaced by the server's suggestion.

## Dependencies

httpx for the check, PySide6 for the window. Without the check the feature would still work, but blindly.

## Failures

| Situation | Reaction |
|---|---|
| Wrong link | Text under the field; nothing is sent |
| 401 or 403 | The login fields open |
| A name such as `a/b` | It is cleaned |
| Another program creates the same file while you think | The file is stored under the next free name |

**Missing:** a duplicate is recognised by the same link only. The same file behind another link is not noticed.

## In production

The check costs one small request. It never happens in the window's thread. Links with secrets are not logged.

## Build it

1. A window with one field and one button.
2. A function that asks for the first byte and returns size and name.
3. Call it in the background, and ignore answers to old questions.
4. Check for duplicates before saving, not while typing.

**Tests:** `test_add_a_link`, `test_what_the_user_typed_stays`, `test_duplicates` in `tests/ui/test_dialogs.py`; `test_b6_duplicates` in `tests/integration/test_engine_service.py`.
**Common mistake:** checking for the file, then creating it later. Only `O_EXCL` closes that gap; see [File management](../03-core-components/file-management.md).

---
Previous: [User interface](../03-core-components/user-interface.md) · [All documents](../README.md) · Next: [Catch browser downloads](catch-browser-downloads.md)
