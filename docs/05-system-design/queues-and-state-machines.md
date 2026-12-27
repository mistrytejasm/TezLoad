# Queues, state machines and idempotency

## Queue

- **What:** a line. Who comes first is served first (FIFO), if there is no other rule.
- **Why:** work arrives faster than it can be done.

```
  add -->  [ 9 | 8 | 7 | 6 ]  --> work, at most 3 at the same time
```

| Queue in TezLoad | Kept in | Limit |
|---|---|---|
| Downloads | SQLite: `queue_id`, `queue_order` | `max_active`, 3 at first |
| Pages of the grabber | Memory: `deque` | 500 pages |
| Questions for the user | Memory: `deque` | One window at a time |
| Changes for the window | Memory: a set | 40 ms or 250 ms |

The download queue is in the database, so it survives a restart. The others may be lost.

**Trade-off:** a queue hides a problem if work always arrives faster than it is done. Then it grows for ever, so give it a limit.

## State machine

- **What:** a thing is always in exactly one state, and only some changes are allowed. If the number of states is fixed, it is a **finite state machine** (FSM).
- **Why:** without it, you get many yes/no variables, such as `is_running`, `is_paused`, `is_done`. With three of them there are 8 combinations, and most make no sense.

```
  bad:   is_running=True, is_paused=True      what does that mean?
  good:  status = PAUSED                      exactly one
```

TezLoad's table is small enough to read at a glance:

**In the source:** `_NEXT` in `tezload/core/models.py`.

The table behind the drawing:

| From | Allowed next states |
|---|---|
| queued | probing, paused, failed |
| probing | downloading, queued, paused, failed |
| downloading | merging, completed, queued, paused, failed |
| merging | completed, queued, paused, failed |
| paused | queued, failed |
| failed | queued |
| completed | queued ("download again") |

`can_change` looks into it, and `_set_status` refuses everything else. The database has the same list of values as a `CHECK` rule, so even a wrong SQL command could not store "pausd".

**Exercise:** why may a finished download only become "queued"? Because "download again" is the only thing that makes sense for it.

**When not:** for a thing with two states, a simple yes/no is fine.

## Idempotency

- **What:** doing something twice has the same result as doing it once.
- **Why:** messages can be repeated, users click twice, programs crash and repeat their last step.

| Operation | Idempotent? | How |
|---|---|---|
| `QueueRunner.fill` | Yes | Starts only what is missing |
| `pause` | Yes | Pausing a paused download changes nothing |
| Registering the browsers | Yes | Writes the same values again |
| A sent form (POST) | No | It could order twice, so TezLoad never repeats it |
| `add_links` with chosen links | Made so | Links that are already waiting are left out |

```
  resume, resume, resume   ==   resume
```

**Trade-off:** it needs a check first, or a unique number for each request.

## Scheduling

The scheduler does not ask "what time is it" but "what happened since my last look". This also makes it robust when a look is late or missing. See [Queues and scheduler](../03-core-components/queues-and-scheduler.md).

## Possible improvement

- Priorities, or a fair share for each queue. Not built.
- One limit for all queues together. Not built: two queues with 3 places each run 6 downloads.

---
Previous: [Event-driven design](event-driven-design.md) · [All documents](../README.md) · Next: [Networking and HTTP explained](networking-and-http.md)
