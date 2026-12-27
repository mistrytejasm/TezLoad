# Concurrency and parallelism

## The words

| Word | Simple meaning |
|---|---|
| **Concurrency** | Many jobs are in progress. One cook watches three pots |
| **Parallelism** | Many jobs happen at the same moment. Three cooks |
| **Process** | A running program with its own memory |
| **Thread** | A line of work inside a process. Threads share memory |
| **Coroutine** | A function that can pause at `await` and let others work |
| **Event loop** | The person who decides which coroutine is next |

A download mostly waits for the network. Waiting needs no second cook. That is why one thread can serve hundreds of connections.

## Asynchronous programming

```
  one thread, three connections

  A: ask.......wait.......read|ask.....wait.....read|
  B:     ask......wait.........read|ask....wait..read|
  C:         ask.....wait....read|
     ^^^^ the thread is busy only during "ask" and "read"
```

- **In TezLoad:** the engine runs on `asyncio`. Every `await` is a place where another coroutine may run.
- **Rule:** no function may block the loop. `time.sleep(5)` would stop all downloads for 5 seconds.
- **When not:** for heavy calculations. They do not wait, so nothing is gained.

## The threads of TezLoad

```
  process TezLoad
   |-- UI thread             Qt: windows, tray, pipe server
   |-- engine thread         asyncio: downloads, queues, database
   |-- helper threads        asyncio.to_thread: flush, rename, checksum
   |-- "ui-helper" (2)       open files, read text files
   `-- one per FTP download  ftplib blocks

  other processes: tezload-host, yt-dlp, Deno, ffmpeg, Defender
```

**Multithreading** is used where a library blocks. **Real parallelism** comes from other processes, such as ffmpeg, and from the helper threads while they wait for the disk. Python itself runs only one line of Python code at a time (the GIL).

## Thread safety and race conditions

A **race condition** means that the result depends on who is faster:

```
  thread 1: read count (5)                 write 6
  thread 2:        read count (5)   write 6
                                    two additions, but the result is 6 and not 7
```

How TezLoad avoids races:

1. **One owner.** Only the engine thread changes downloads. Others get copies.
2. **Messages** instead of shared data between the threads.
3. **No `await` inside a step that must be complete.** In `HttpTransfer._fetch`, writing the bytes and moving the position belong together.
4. **Locks** only where commands can overlap: `DownloadManager._lock`, one for each download.

**In the source:** `EngineService._submit` in `tezload/core/service.py`.

It wraps the work into a coroutine and gives it to the loop of the engine thread.

`run_coroutine_threadsafe` is the only door into the engine thread. If the loop has already ended, the caller gets a failed `Future` and does not wait for ever.

## Deadlocks

Two people wait for each other, for ever:

```
  A holds key 1, wants key 2   <---->   B holds key 2, wants key 1
```

- **In TezLoad:** a command takes at most one download lock at a time, so a circle is not possible. The UI never waits for the engine with a blocking call, except at the very start and end.
- **Rule for your program:** always take locks in the same order, and hold them for a short time. `refresh_link` asks the network *before* it takes the lock.

## Producer and consumer

One side makes work, the other does it, with a line in between.

| Producer | Line | Consumer |
|---|---|---|
| Connections | The network buffer of the system | `_fetch`, which writes to the disk |
| Engine | Signals of Qt | Window |
| Browser | Questions in `MainWindow._waiting` | The user |

## Backpressure

**What:** the slow side tells the fast side to wait. Without it, memory fills up.

```
  server ==> network buffer ==> _fetch ==> disk
                 full  <-------- reads slower (disk or limit)
  server waits <---- TCP says "stop"
```

- **In TezLoad:** the next piece is read only when the last one is written. The pipe server has limits for messages, clients and unsent data.
- **A mistake to avoid:** one task that reads and puts everything into an endless list, and another that writes.

## Structured tasks

`asyncio.TaskGroup` starts the connections of a download. It guarantees that none survives: when one fails, the others are cancelled, and the block ends only after all have ended. Lost tasks that nobody watches are a common mistake in async programs.

## Cancelling

`task.cancel()` raises `CancelledError` at the next `await`. Two rules:

- Never swallow it. After cleaning up, raise it again.
- Protect steps that must not stop in the middle:

**In the source:** `run_to_end` in `tezload/engine/transfer.py`.

`run_to_end` starts the work as its own task and shields it. If the caller is cancelled, it still waits for the end of the work, and passes the cancellation on afterwards.

## Resource management

Everything that is opened must be closed, also after an error: files, connections, processes. `with` and `async with` do this. For yt-dlp, the system itself helps with a job object or a process group.

## When to use what

| Task | Good choice |
|---|---|
| Many network requests | asyncio |
| A library that blocks | A thread |
| Heavy calculation in Python | Another process |
| Slow disk work in an async program | `asyncio.to_thread` |

**Possible improvement:** `write_at` runs on the engine thread. A writer thread with a short line would keep a slow disk from holding up other downloads.

---
Previous: [Architecture principles](architecture-principles.md) · [All documents](../README.md) · Next: [Event-driven design](event-driven-design.md)
