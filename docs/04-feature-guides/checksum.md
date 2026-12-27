# Checksum

**Status:** Implemented: MD5 and SHA-256.

## Overview

A **checksum** is a fingerprint of a file. If one bit changes, the checksum is completely different. Many projects publish it next to the download. TezLoad can compare it for you.

## For the user

In "Add a download" under **More options**, paste the value into **Checksum**. MD5 has 32 characters, SHA-256 has 64. If the file does not match, the download fails and the file does not get its final name.

**What it proves:** with SHA-256 from a trustworthy page, the file is exactly the one of the author. MD5 only protects against accidents, because attackers can make two files with the same MD5.

## Inside

```
  all bytes there --> flush --> read the whole file again --> compare
                                                         |         |
                                                      equal     different
                                                         |         |
                                                      rename    failed, code "checksum"
```

**Sequence:** `Transfer.finish` -> helper thread with `file_hash` -> result -> rename.

**Data flow:** text of the user -> `sha256:...` in `downloads.checksum` -> comparison.

## Source

| Part | File | Name |
|---|---|---|
| Read the text | `tezload/engine/files.py` | `parse_checksum` |
| Calculate | `tezload/engine/files.py` | `file_hash` |
| Use | `tezload/engine/transfer.py` | `Transfer.finish` |

## In the source

**In the source:** `file_hash` in `tezload/engine/files.py`.

It reads the file from the beginning to the end and calculates the checksum.

- The file is read in blocks of 4 MiB, so a file of 50 GB needs no more memory than a small one.
- It runs in a helper thread. `stop` ends it when the user presses Pause; a thread cannot be cancelled from outside.
- `usedforsecurity=False` allows MD5 on systems that forbid it for security purposes.

**Why not calculate during the download?** The bytes arrive in several parts and not in order. A checksum needs them from first to last.

## Dependencies

`hashlib` of Python.

## Failures

| Situation | Reaction |
|---|---|
| Value too short or with other letters | Refused at once |
| Not equal | The download fails. **Restart** loads the file again |
| Pause during the calculation | It stops, and starts again at the next resume |

**Missing:** SHA-1 and SHA-512, and finding a published checksum automatically.

## In production

The time depends on the disk: about 2 to 10 seconds for 1 GB is a normal range, but this was not measured here.

## Build it

Test with the known SHA-256 of an empty file. **Common mistake:** reading the whole file with `read()`.

**Tests:** `test_a11_checksum`, `test_checksum_text`, `test_pause_during_checksum`.

---
Previous: [Refresh an expired link](refresh-an-expired-link.md) · [All documents](../README.md) · Next: [Logins and proxy](logins-and-proxy.md)
