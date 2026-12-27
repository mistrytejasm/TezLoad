# Private windows

**Status:** Implemented for downloads that come from a private browser window.

## Overview

Whoever uses a private window does not expect to find the file in a list for ever. Such downloads leave no trace in TezLoad's database.

## For the user

1. Allow the extension in private windows: on the extensions page of the browser, "Allow in Incognito".
2. Download as usual. The entry is in the list only until TezLoad ends.
3. If you exit too early, the unfinished file is deleted. TezLoad warns you.

The **finished file stays** on your disk. It would be useless otherwise. Your internet provider and the website still see the download.

## Inside

```
  extension: incognito = true
        |
        v
  message "private": true --> RequestContext.private
        |
        v
  DownloadStore.add(private=True) --> number -1, -2, ...   only in memory
        |
        v
  part file "~tezload-3fa9....tezpart"   says nothing about the content
        |
        +--> finished: normal file name
        +--> app ends: part file is deleted
        `--> crash: the next start finds and deletes it
```

**Sequence:** as in [Catch browser downloads](catch-browser-downloads.md); only storing is different.

**Data flow:** nothing goes to the database, the export, or the text of notifications.

## Source

| Part | File | Name |
|---|---|---|
| Numbers | `tezload/storage/repositories.py` | `DownloadStore.add` |
| Names | `tezload/engine/files.py` | `private_name`, `private_parts`, `delete_private` |
| Cleaning | `tezload/core/engine.py` | `_clean_private_leftovers` |
| Notification | `tezload/ui/tray.py` | `Tray._tell_ended` |

## In the source

**In the source:** `delete_private` in `tezload/engine/files.py`.

It deletes one file or folder of a private download. If it is in use, the next start of TezLoad tries again.

Deleting by a pattern is dangerous, so it is strict: the full name must match (`fullmatch`), and links to other folders are never followed.

A negative number is a simple mark. `Download.private` needs no extra field, and a mistake would be noticed at once, because the database never gives negative numbers.

## Dependencies

None.

## Failures

| Situation | Reaction |
|---|---|
| Crash | The next start deletes the unfinished file |
| The drive is not connected then | The file stays until a later start |

**Missing:** a private mode for links that you paste into TezLoad yourself. The operating system may still remember names, for example in "recent files".

## Build it

Decide first which places know about a download: database, log, export, notification, file names. Then go through them one by one. **Common mistake:** forgetting the notification history of Windows.

**Tests:** `test_c9_private_downloads_are_never_saved`, `test_private_leftovers_of_a_crash_are_deleted`, `test_private_download_leaves_nothing_on_disk`.

---
Previous: [FTP downloads](ftp-downloads.md) · [All documents](../README.md) · Next: [Remove, export and import](remove-import-export.md)
