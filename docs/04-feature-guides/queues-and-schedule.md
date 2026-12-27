# Queues and schedule

**Status:** Implemented.

## Overview

Collect downloads during the day and let them run at night, a few at a time.

![Queues and schedule](../images/queues.png)

## For the user

1. **Queues** (Ctrl+U): the main queue exists; **New** makes another one.
2. **Downloads at once**: 1 to 50. Three is a good start.
3. **Schedule**: a start time, perhaps a stop time, on days of the week or once.
4. Put downloads into the queue with **Add to queue**, or by dragging them.
5. Change the order with Alt+Up and Alt+Down.

A new queue does not run by itself. Press **Start queue** or use a schedule. TezLoad must be running, and the PC must be awake.

## Inside

```
  Scheduler (every 5 s)        QueueRunner              DownloadManager
       | "start queue 2"            |                         |
       |--------------------------->| start(2)                |
       |                            | fill(2): 3 places free  |
       |                            |---- start 7, 8, 9 ----->| tasks
       |                            |                         |
       |                            |<---- job_ended(8) ------|
       |                            | fill(2): 1 place free   |
       |                            |---- start 10 ---------->|
       | "stop queue 2" at 06:00    |                         |
       |--------------------------->| stop(2) ---- pause ---->| back to "queued"
```

**Data flow:** `Queue` in the table `queues` (schedule as JSON) -> `QueueRunner.queues` in memory -> starts.

## Source

| Part | File | Name |
|---|---|---|
| Window | `tezload/ui/queues_dialog.py` | - |
| Rules when saving | `tezload/core/engine.py` | `Engine.save_queue` |
| Running | `tezload/core/queues.py` | `QueueRunner` |
| Times | `tezload/core/scheduler.py` | `Scheduler`, `last_action`, `is_open` |
| Order | `tezload/core/engine.py` | `Engine.move` |

## In the source

**In the source:** `Scheduler.due` in `tezload/core/scheduler.py`.

For each queue with a schedule it asks what has happened since the last look, and returns a list such as "start queue 2".

`clock` is a parameter. A test gives it a fake clock and plays a whole week in a moment. More in [Queues and scheduler](../03-core-components/queues-and-scheduler.md).

## Dependencies

Only the standard library.

## Failures

| Situation | Reaction |
|---|---|
| Two queues with the same name | Refused |
| Deleting a queue | Its downloads move to the main queue. The main queue cannot be deleted |
| The PC slept through the start | The queue starts after waking up |
| A download fails | The next one starts. The failed one is not tried again by the queue |

**Missing:** TezLoad does not wake the PC, and there are no priorities besides the order.

## Build it

First a queue with a limit, then the order, then the clock. **Common mistakes:** comparing "is it exactly 22:00"; forgetting that a window can go over midnight.

**Tests:** `test_b2_*`, `test_b3_*`.

---
Previous: [Speed limit and network speed](speed-limit-and-network-speed.md) · [All documents](../README.md) · Next: [When everything is finished](when-finished.md)
