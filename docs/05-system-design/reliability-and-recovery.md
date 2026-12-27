# Reliability and recovery

A download manager is used because things go wrong. This page shows the ideas that keep files correct.

## Fault tolerance

- **What:** the program goes on although a part fails.
- **Example:** one of eight connections breaks. Seven go on, the eighth tries again.
- **Limit:** a disk that lies about "written" cannot be repaired by a program.

## Retry

Not every error should be tried again:

```
  error
    |
    +-- line broke, 500, 503, 429 -------> try again
    +-- 404, 403, wrong login -----------> trying again changes nothing: stop
    `-- file changed --------------------> dangerous: ask the user
```

In TezLoad the kind of the exception decides: `Temporary` or `DownloadError`.

## Exponential backoff

- **What:** wait longer after each failure: 1, 2, 4, 8 ... seconds, at most 60.
- **Why:** a server with too much work is not helped by more requests.
- **Jitter:** a random part, so that not all connections return at the same moment.

**In the source:** `Backoff.delay` in `tezload/engine/retry.py`.

Wait = 1 second, doubled after every failure, at most 60 seconds, times a random number between 0.5 and 1. If the server asks for a longer wait (`Retry-After`), that one counts.

```
  failure  1    2     3        4                5
  wait     1s   2s    4s       8s               16s     (each times 0.5 to 1.0)
           |-|  |--|  |----|   |--------|       |----------------|
```

After 8 failures without a new byte, the download fails. If bytes arrive in between, the count starts again. So a bad line that moves forward slowly can finish a large file.

**When not to use:** when a person waits in front of the screen for a quick answer.

## Durability: is it really on the disk?

`write()` only gives bytes to the system. They can stay in memory for seconds. `fsync()` waits until the disk has them.

```
  wrong order                          right order (TezLoad)
  1. save position "50 MB"             1. copy the position in memory
  2. power cut                         2. fsync the file
  3. the file has only 49 MB           3. save the position
     --> a hole, nobody notices        power cut at any point: at worst, load a bit again
```

**Cost:** a flush takes time. That is why TezLoad does it once a second and not after each piece.

## Transactions

- **What:** several changes, all or nothing.
- **In TezLoad:** SQLite. Position and segments are saved together.

## Atomic change

A file that must never be half written is written under another name and then renamed. Used for `active.json` of the tools, and for the final file name.

## Recovery

| After | At the next start |
|---|---|
| Crash or power cut | "Running" becomes "paused"; saved positions are used |
| Crash during a video | Cookie files are deleted; uncertain parts are loaded again |
| Crash with a private download | Its unfinished file is deleted |
| Crash of the extension's worker | The paused browser download continues |
| Crash during an update of a tool | The old version is still active |

## Do not trust, check

Saved positions, imported lists, settings of the extension, messages and names from servers: everything is checked when it is read. A damaged value leads to "start again" and never to a damaged file.

## Logging and observability

- **Logging:** the program writes down what happens. **Observability:** you can tell from outside what is going on inside.
- **In TezLoad:** `logs/host.log` has one line for each message of the browser: time, type and result, never a link. Other messages use Python's `logging`, but the app has no file for them. In the installed app they are lost. This is a real weakness: see the [review](../11-improvements/technical-review.md).
- **Privacy rule:** links can hold secret keys. So only the type of an error and the place in the code are logged.

```
  good:  ERROR Unexpected KeyError  File "manager.py", line 412
  bad:   ERROR failed: https://files.example.com/a.zip?key=SECRET
```

## Used here and possible later

| Used | Possible improvement, not built |
|---|---|
| Backoff with jitter | Notice that the network is gone, and continue when it is back |
| Flush before saving | The same for the part files of videos |
| Checks when reading | A backup copy of the database |
| - | A log file with a button "Copy for a report" |

---
Previous: [Networking and HTTP explained](networking-and-http.md) · [All documents](../README.md) · Next: [Security](security.md)
