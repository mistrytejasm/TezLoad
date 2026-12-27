# Queues and scheduler

A **queue** is a line of downloads that wait for their turn. The **scheduler** starts and stops queues at chosen times. The code is in `tezload/core/queues.py` and
`tezload/core/scheduler.py`.

**Why?** Twenty downloads at the same time share one internet line. Three after each other are finished earlier one by one, and the PC stays usable.

## How a queue works

```
  Queue "Main", at most 3 at once

  waiting (in order)              running                      ended
  +-----+-----+-----+            +-----+-----+-----+
  |  7  |  6  |  5  |  -fill()-> |  4  |  3  |  2  |  ------->  1
  +-----+-----+-----+            +-----+-----+-----+
                 ^                                 |
                 |          job_ended()            |
                 +---------------------------------+
                     a free place: take the next
```

**In the source:** `QueueRunner.fill` in `tezload/core/queues.py`.

1. Is the queue not running? Do nothing.
2. Free places = limit - running downloads.
3. Start that many waiting downloads, in their order.
4. Nothing runs and nothing waits any more? The queue has ended, and its last action may follow.

`fill` is called after everything that could make a place free: a download ended, was added, moved, or the limit was changed. It can be called too often without
harm, because it only does what is missing. That is called *idempotent*.

A queue runs only after **Start queue**, a schedule, or "Download now" for a list. In a queue that is stopped, downloads just wait.

## Details that matter

- `_worked` remembers if the queue has started anything. A queue that was empty from the beginning does not trigger "shut down the PC".
- A failed download does not block the queue. The next one starts.
- **Download now** ignores the limit, because the user said "now". It still counts as running, so the queue starts fewer others.
- `stop` pauses the running downloads and puts them back to "queued", so they continue at the next start.

## The schedule

A schedule has a start time, perhaps a stop time, and either days of the week or one date.

```
  Monday                         Tuesday
  ------+------------------------+--------+---------->
        22:00                    00:00    06:00
        |======== window =================|
        start                             stop      (stop is earlier than start: the next day)
```

Every 5 seconds the engine asks: which starts and stops lie between my last look and now?

**In the source:** `last_action` in `tezload/core/scheduler.py`.

It lists all start and stop times of the plan in this period and returns the newest one. If a stop and a start fall on the same minute, the start wins.

**Why not simply "is it 22:00 now?"** The PC may have been asleep at 22:00. With "what happened since the last look", the start is noticed after waking up. If a start and a stop were both
missed, only the newest counts. If the clock was set back, nothing happens.

When the app has just started, a queue begins only if the time is inside a window with a stop time.

## Failures and limits

| Situation | Reaction |
|---|---|
| Start and stop are equal, no day chosen, wrong date | Refused when saving, with a text |
| One schedule raises an error | It is logged, the others go on |
| TezLoad is closed or the PC sleeps | Nothing starts. TezLoad does not wake the PC |

**Tests:** `tests/unit/test_organising.py` uses a fake clock; nobody has to wait until midnight. `test_b2_limit_and_order` checks the limit.

**Guide for users:** [Queues and schedule](../04-feature-guides/queues-and-schedule.md).

---
Previous: [Download manager](download-manager.md) · [All documents](../README.md) · Next: [File management](file-management.md)
