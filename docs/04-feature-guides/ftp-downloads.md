# FTP downloads

**Status:** Partially implemented: one connection, no proxy.

## Overview

FTP is an old way to transfer files, still used by some universities and archives. FTPS is the encrypted kind. SFTP is something different and not implemented.

## For the user

Paste an `ftp://` or `ftps://` link as usual. Without a login, TezLoad signs in as a guest ("anonymous"). Plain FTP is not encrypted: everybody on the way can read the password and the file.

## Inside

```
  engine thread (asyncio)                helper thread (ftplib blocks)
        |                                        |
        | _open ------------------------------->| connect, login
        |                                        | SIZE, MDTM, REST 1
        |<------------ size, date, resumable? ---|
        | _pump ------------------------------->| RETR file, from position
        |                                        | block --> write --> move position
        |<--- run_coroutine_threadsafe: limit ---|
        |                                        |
        | pause: stop() wakes the thread ------->| ends, nothing is written afterwards
```

FTP uses two connections: one for commands, one for the data.

**Data flow:** server -> socket -> 64 KB blocks -> `.tezpart` -> final file. Positions are saved like those of HTTP, with one segment.

## Source

| Part | File | Name |
|---|---|---|
| Connection | `tezload/engine/ftp_task.py` | `FtpConnection` |
| Download | `tezload/engine/ftp_task.py` | `FtpTransfer` |
| Shared parts | `tezload/engine/transfer.py` | `Transfer` |

## In the source

**In the source:** `_in_thread` in `tezload/engine/ftp_task.py`.

It gives blocking work to a helper thread and waits for the result.

A thread cannot be stopped from outside. `shield` protects the waiting from the cancellation; `link.stop()` closes the socket, so the blocked `recv` returns; then the code waits for the real end. Only so is it certain that nobody writes into the file after "Pause".

## Dependencies

`ftplib` of Python. It blocks, hence the thread.

## Failures

| Situation | Reaction |
|---|---|
| The server cannot resume | Starts from zero after a pause |
| Size or date has changed | The user decides, nothing is mixed |
| A proxy is set | "FTP links do not work while a proxy is set" |
| Unknown certificate (FTPS) | Refused |

**Missing:** several connections, folders, SFTP.

## Build it

Use `ftplib.FTP.transfercmd` with `rest=`. **Common mistakes:** text mode instead of `TYPE I` changes the bytes; not reading the final answer, which tells if the file was complete.

**Tests:** 9 tests in `tests/integration/test_ftp.py` with a small server.

---
Previous: [Logins and proxy](logins-and-proxy.md) · [All documents](../README.md) · Next: [Private windows](private-windows.md)
