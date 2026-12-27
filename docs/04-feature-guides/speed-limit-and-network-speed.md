# Speed limit and network speed

**Status:** Implemented. For videos the limit counts for each one, not for all together: partially implemented.

## Overview

A limit keeps the line free for a video call. The network speed shows what the whole PC receives, so you can see if TezLoad uses all of it.

## For the user

- For everything: **Speed limit for everything** (Ctrl+Shift+L), or Settings > Downloads.
- For one: right-click > speed limit.
- Below the list you see two numbers: the speed of your files, and the speed of the whole PC.

If your files load at 5 MB/s and the network shows 11 MB/s, another program uses the rest.

## Inside: the token bucket

```
        refills with e.g. 1 MB every second
                    |
                    v
             +-------------+
             |   tokens    |   at most half a second's worth
             +------+------+
                    |
   piece of 64 KB arrives: take 64 K tokens
                    |
      enough? -- yes --> read on
         |
         no --> wait until the bucket is not in debt
```

Not reading is enough to slow down the sender: the network buffers fill, and TCP tells the server to wait. That is called **backpressure**.

**Sequence:** `_fetch` writes a piece -> `throttle` -> bucket of this download -> bucket for all -> next piece.

**Data flow:** the limit in the settings or in `downloads.speed_limit` -> `TokenBucket.set_rate` -> waiting times.

## Source

| Part | File | Name |
|---|---|---|
| Bucket | `tezload/core/limiter.py` | `TokenBucket` |
| Which buckets | `tezload/core/manager.py` | `DownloadManager._env`, `set_speed_limit` |
| Use | `tezload/engine/transfer.py` | `Transfer.throttle` |
| Whole PC | `tezload/core/network.py` | `NetworkMeter`, `received` |

## In the source

**In the source:** `TokenBucket.take` in `tezload/core/limiter.py`.

Think of a bucket that is filled with coins at the speed of the limit. Every received byte costs one coin.

- `_turn` is a lock with a line: the connections are served one after the other, so none starves.
- The bucket may go below zero. Then the caller waits exactly as long as the debt needs.
- `_changed` wakes the caller when the user changes the limit. Otherwise a very low limit would still hold it up for a long time.

## Dependencies

No library. The network speed comes from Windows (`GetIfTable2`) or from `/sys/class/net` on Linux. Only real adapters are counted, because a VPN would count everything twice.

## Failures

| Situation | Reaction |
|---|---|
| Limit below 1 KB/s | Refused |
| An adapter is unplugged or restarted | Counted as zero, not as a huge number |
| The system gives no numbers | The display is left out |

**Weakness:** yt-dlp has its own limit. Three videos with a limit of 1 MB/s use up to 3 MB/s.

## In production

The test `test_a9_speed_limit` measures time. On a very busy PC it can fail; run it again alone.

## Build it

Write the bucket with a clock that you can replace, and test it without waiting. **Common mistakes:** `sleep` for a fixed time after each piece; a full bucket after a long pause, which allows a huge burst.

**Tests:** `test_a9_*` in `tests/unit/test_organising.py` and `tests/integration/test_http.py`, `tests/unit/test_network.py`.

---
Previous: [Progress window](progress-window.md) · [All documents](../README.md) · Next: [Queues and schedule](queues-and-schedule.md)
