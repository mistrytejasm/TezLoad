# When everything is finished

**Status:** Implemented. A real sleep and shutdown was NOT TESTED; the tests use a replacement.

## Overview

Start a long queue in the evening, go to bed, and the PC switches itself off.

## For the user

In **Queues**, choose at **When the queue is finished**: close TezLoad, sleep, or shut down. When the time comes, a window counts down 60 seconds. **Cancel, keep the PC on** stops it.

## Inside

```
  last download of the queue ends
        |
        v
  _queue_finished: remember the action
        |
        v
  _busy()?   another queue, a running download, an open question
        | no
        v
  countdown 60, 59, 58 ...  --- new download? ---> stop, and wait again
        |                   --- cancel --------> forget the action
        v
  EXIT: event ExitRequested       SLEEP, SHUTDOWN: power.run()
```

**Data flow:** `Queue.after_action` -> `Engine._after` -> events `FinishCountdown` -> window -> system call.

## Source

| Part | File | Name |
|---|---|---|
| Countdown | `tezload/core/engine.py` | `Engine._maybe_count_down`, `_count_down` |
| Window | `tezload/ui/questions.py` | `FinishDialog` |
| System | `tezload/core/power.py` | `run` |

## In the source

**In the source:** `Engine._count_down` in `tezload/core/engine.py`.

It counts 60 seconds down and tells the window each second. After every second it looks whether a new download has begun.

The three ends are clearly separated: a new download pauses the plan, the user cancels it, or it happens. `run_power` is a parameter of `Engine`, so no test can ever switch off a real PC.

## Dependencies

`shutdown.exe` and `powrprof` on Windows, `systemctl` on Ubuntu. Windows is not forced (no `/f`), so other programs can still ask you to save.

## Failures

| Situation | Reaction |
|---|---|
| The queue was empty from the start | Nothing happens |
| All downloads failed | The queue is finished too, so the action runs |
| Another program blocks the shutdown | The PC stays on |

**Missing:** no action after a single download that is not in a queue run.

## Build it

Write the countdown with a time step that a test can set to 0. **Common mistake:** shutting down while another queue still works.

**Tests:** `test_b4_when_finished`, `test_b4_waits_for_other_downloads`, `test_a_new_download_stops_the_countdown`.

---
Previous: [Queues and schedule](queues-and-schedule.md) · [All documents](../README.md) · Next: [Many links at once](many-links.md)
