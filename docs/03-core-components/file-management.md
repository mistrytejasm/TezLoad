# File management

`tezload/engine/files.py` creates, names, moves and checks files. It is small, but mistakes here would be the worst ones: a lost or overwritten file.

## From the server's name to a safe name

The name comes from a server, so it can be anything, also an attack: `../../Startup/virus.exe`.

**In the source:** `clean_name` in `tezload/engine/files.py`.

It works through the name step by step: repair the characters, keep only what stands after the last `/` or `\`, remove hidden marks, replace forbidden characters with `_`, cut dots and spaces at the end, avoid reserved names, and shorten it. If nothing is left, the name is `download`.

| Input | Result | Why |
|---|---|---|
| `../../start.bat` | `start.bat` | Only the last part counts, so no name can leave the folder |
| `CON.txt` | `_CON.txt` | Windows reserves some names for devices |
| `photo` + hidden mark + `gpj.exe` | the mark is removed | Some marks turn text around, so that an `.exe` looks like a `.jpg` |
| `a:b?.zip` | `a_b_.zip` | Not allowed on Windows |
| 400 letters `.mp4` | shortened, `.mp4` stays | The system has a limit |
| nothing | `download` | A file needs a name |

The Windows rules are used on Ubuntu too, because files are often copied to a USB drive.

## The life of a file

```
  reserve()            NAME.tezpart is created, empty. Both names must be free
     |
     v
  PartFile             bytes are written at the right places; sync() forces them to the disk
     |
     v
  checksum (if given)
     |
     v
  move_to_final()      NAME.tezpart --> NAME. The disk only changes the name, no copy
     |
     v
  mark_from_internet() Windows then warns before a program is opened
```

As long as a file ends in `.tezpart`, it is not complete. Whoever sees `NAME` can trust that all bytes are there.

## Never overwrite

**In the source:** `reserve` in `tezload/engine/files.py`.

It makes the folder, tries the names one after the other, and creates an empty part file for the first one that is free. It returns the name and the path of the part file.

`O_CREAT | O_EXCL` means: "create it, and fail if it exists". The system does both in one step. A check first and a creation afterwards would leave a gap in which another program could
create the same file. If the name is taken, the next one is tried: `NAME (1)`, `NAME (2)`.

Between the start and the end of a download someone may create a file with the final name. So the last step checks again. On Windows, `rename` refuses an existing target. Linux would
replace it silently; there the name is first taken with an empty file.

Only with the answer **Replace** is a file replaced, and only when the new one is complete.

## Folders

```
  Downloads/TezLoad/              Settings > Downloads > Download folder
     |-- Compressed/              .zip .rar .7z ...
     |-- Documents/               .pdf .docx ...
     |-- Music/                   .mp3 .m4a ...
     |-- Video/                   .mp4 .mkv ...
     |   `-- My film [3f...a1].tezpart/     a video in work is a folder
     `-- Programs/                .exe .msi ...
```

TezLoad creates a folder only when it is needed. The part file is always in the target folder, so the last step is a fast change of the name. If you change the folder of an unfinished
download, the part file is copied, forced to the disk, and only then is the old one deleted.

## Deleting

TezLoad deletes only its own files: part files with its ending, and finished files only when you check **Also delete the finished files from the disk**. They do not go to the Recycle Bin.

## Errors

**In the source:** `disk_error` in `tezload/engine/files.py`.

It turns an error of the system into one of our own errors with a text that a user understands.

| Situation | Reaction |
|---|---|
| Disk full | Own code `disk_full`. The free space is also checked before the start |
| A virus scanner holds the file | The renaming is tried for 5 seconds |
| Drive not connected | The progress is kept |
| The path would be too long for Windows | The name is shortened to fit |

**Limits:** file permissions are the usual ones of the user; TezLoad does not change them. An unplugged disk on Linux only shows as a missing folder.

**Tests:** `tests/unit/test_files.py` tries random names (hypothesis) and checks that every result is safe and stays the same when it is cleaned again.

---
Previous: [Queues and scheduler](queues-and-scheduler.md) · [All documents](../README.md) · Next: [Persistence](persistence.md)
