# Virus scan and safe opening

**Status:** Implemented on Windows. On Ubuntu there is no scan; there TezLoad asks before it opens a program.

## Overview

Files from the internet can be dangerous. TezLoad helps in two ways: it can let Microsoft Defender look at each finished file, and it never opens an unknown program without a question.

## For the user

- Settings > Downloads: "Scan finished files with Microsoft Defender". Off at first, because Defender usually watches new files anyway.
- TezLoad only shows the result. It never deletes a file by itself.
- When you open an `.exe`, Windows warns you, because the file carries the mark of the internet.

## Inside

```
  completed --> mark "from the internet" (Windows)
        |
        v
  scan wanted? --> MpCmdRun.exe -Scan -ScanType 3 -File ... -DisableRemediation
        |                |
        |                +-- 0 ----------------------> clean
        |                +-- 2 and text "threat" ----> warning
        |                `-- anything else ----------> "could not scan"
        v
  user opens it --> program? --> marked? -- no --> ask first
                                    | yes
                                    v
                              Windows itself warns
```

**Sequence:** `StatusChanged(completed)` -> `Engine._scan` in the background -> event `ScanFinished` -> message.

**Data flow:** path -> Defender -> `(clean, text)` -> window. The file is not sent anywhere by TezLoad.

## Source

| Part | File | Name |
|---|---|---|
| Scan | `tezload/core/scan.py` | `find_scanner`, `scan` |
| Mark | `tezload/engine/files.py` | `mark_from_internet` |
| Opening | `tezload/ui/system.py` | `open_path` |

## In the source

**In the source:** `mark_from_internet` in `tezload/engine/files.py`.

It writes the mark "this file comes from the internet" to the finished file. Disks that do not know such marks are fine too.

`Zone.Identifier` is a hidden second stream of the file on NTFS disks. Browsers write the same mark. Zone 3 means "internet".

**In the source:** `open_path` in `tezload/ui/system.py`.

It checks that the file still exists. Is it a program without the internet mark? Then it asks the user first. After that, the system opens it.

## Dependencies

Microsoft Defender, a part of Windows. With another virus scanner installed it may be switched off; then the scan says that it could not run.

## Failures

| Situation | Reaction |
|---|---|
| Defender missing or off | A message, never "clean" |
| Longer than 10 minutes | Stopped, "took too long" |
| A disk without this mark (FAT32) | TezLoad asks before opening a program |

**Missing:** a scan on Ubuntu, for example with ClamAV.

## Build it

**Common mistake:** reading only the exit code. For Defender, 2 can mean "threat found" or "the scan failed". Never tell the user "clean" when you do not know.

**Tests:** `test_e8_virus_scan_results`, `test_programs_need_the_internet_mark`, `test_an_unknown_program_is_not_opened_without_a_question`.

---
Previous: [Remove, export and import](remove-import-export.md) · [All documents](../README.md) · Next: [Video tool updates](video-tool-updates.md)
