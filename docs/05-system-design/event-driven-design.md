# Event-driven design

## Events and commands

- A **command** says: "please do this". It has one receiver and may be refused. `pause(5)`
- An **event** says: "this has happened". It may have many listeners, and nobody can refuse it. `StatusChanged(5, paused)`

```
                 command: "please pause 5"
   +--------+ ------------------------------> +--------+
   | window |                                 | engine |
   +--------+ <------------------------------ +--------+
                 event: "5 is paused now"
```

## Why not call the window directly?

The engine could call `window.table.update(...)`. Then it would need to know the window, would run Qt code on a wrong thread, and could not work without a window. With events, the engine knows only a function `emit`.

| Who listens | What they do with `StatusChanged` |
|---|---|
| `DownloadModel` | Changes the row |
| `MainWindow` | Closes an old question, offers a new link |
| `Tray` | Shows a message |
| `cli.show_event` | Prints a line |

A new listener needs no change in the engine.

## Events in TezLoad

**In the source:** `ProgressChanged` in `tezload/core/events.py`.

An example is `ProgressChanged`. It holds: number of the download, bytes done, total bytes, speed in bytes per second, seconds left, number of connections, and a copy of all segments. Unknown values are empty.

- `frozen=True`: nobody can change an event after it was made. So threads can share it without locks.
- Lists in it are copies. If the engine gave away its own list, the window would see it change while painting.

## The way over the thread border

```
  engine thread                       UI thread
  emit(event)
     |
     v
  Bridge.emit_event --> Qt signal --> Qt's line of messages --> Bridge.event --> listeners
                                (order is kept)
```

## Two ways to send a command

The window uses method names: `Bridge.call("pause", 5)`. There are also command classes such as `PauseDownload` in `core/events.py`, handled by `DownloadManager.handle`. Today only tests use them. This is a leftover of the first phase; see the [review](../11-improvements/technical-review.md).

## Order and lost events

- Events of one download arrive in the order in which they were sent.
- The first snapshot and the events could overlap. `Controller` keeps events until the snapshot is there.
- After a change of lists or settings, the engine sends only `ListsChanged`, and the window asks for a new snapshot. That is simpler than an event for each detail.

## Trade-offs

| Benefit | Price |
|---|---|
| Parts do not know each other | It is harder to follow who reacts |
| Easy to test | You must think about order |
| The window is never blocked | It shows a state that is a few milliseconds old |

**When not to use events:** when you need an answer at once. Then a normal call is clearer.

## Too many events

1000 events a second would block the window. TezLoad sends progress at most 4 times a second for each download and collects changes before painting: [Progress tracking](../03-core-components/progress-tracking.md).

The full list is in [Events](../07-code-reference/events.md).

---
Previous: [Concurrency and parallelism](concurrency-and-parallelism.md) · [All documents](../README.md) · Next: [Queues, state machines and idempotency](queues-and-state-machines.md)
