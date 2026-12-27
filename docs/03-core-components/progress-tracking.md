# Progress tracking

How a received byte becomes a moving bar, without making the PC busy.

## The way

```
  _fetch() writes bytes, moves seg.pos          thousands of times a second
        |
        v
  _housekeeping() --> report()                  4 times a second
        |  SpeedMeter: average of the last 3 seconds
        v
  event ProgressChanged  (copies)               engine thread
  ======================================================== Qt signal
        v                                       UI thread
  DownloadModel.apply()                         stores the values, marks the row as changed
        |
        v
  DownloadModel.flush()                         at most every 250 ms, all rows together
        |
        v
  table, details, progress window, tray
```

The engine never sends an event for each piece of data. With 20 downloads and 8 connections each, that would be many thousands a second, and the window would do nothing but paint.

## The numbers

**In the source:** `Transfer.report` in `tezload/engine/transfer.py`.

It collects these numbers and sends them as the event `ProgressChanged`:

| Number | How |
|---|---|
| Bytes done | Sum of `pos - start` over all segments |
| Percent | Done / total x 100. Unknown when the server gives no size |
| Speed | Bytes of the last 3 seconds / time |
| Time left | (total - done) / speed |

**In the source:** `SpeedMeter.update` in `tezload/engine/transfer.py`.

It remembers pairs of time and bytes, forgets those older than 3 seconds, and divides the difference between the newest and the oldest.

**Example:** 3 seconds ago 100 MB were done, now 115 MB. The speed is 5 MB/s. If 285 MB are missing, the time left is 57 seconds. Why an average? The speed changes all the time. A short
moment would jump from 0 to 20 MB/s; an average over everything would react too slowly after a pause.

If `done` becomes smaller, the download has started again, and the meter forgets its old points.

## Unknown size

Some servers do not say how large a file is. Then there is no percentage. The progress window shows the bytes and a bar that only moves.

## Collecting changes in the window

**In the source:** `DownloadModel._touch` in `tezload/ui/model.py`.

It writes the number of the changed download on a list and starts a timer. When the timer ends, all changed rows are painted together.

A change of the status (`regroup`) is shown after 40 ms, because the user waits for the reaction to a click. Progress may wait 250 ms. Changes in between are collected.

## Polling or events?

- **Polling:** the window asks "anything new?" again and again. Simple, but it wastes work, or it reacts late.
- **Events:** the engine tells when something is new. TezLoad does this.

Two exceptions poll, because nobody can tell them: the network speed (read every second from the system) and the extension, which asks every second whether a video look-up is ready.

## Staying in step

The window gets a full copy at the start (the snapshot) and then only changes. If an event arrives while the snapshot is on its way, `Controller` keeps it and uses it afterwards. When a download ends, the
model sets the speed to zero by itself, so no old number stays.

## Videos

yt-dlp prints lines with its progress. `MediaTransfer._progress` reads them and sends the same event `ProgressChanged`. The size can be a guess, so the percentage may move a little back. There are no parts to
show for a video.

**Tests:** `tests/ui/test_model.py`, `tests/ui/test_progress_window.py`, `tests/unit/test_network.py`.

---
Previous: [Persistence](persistence.md) · [All documents](../README.md) · Next: [Metadata extraction](metadata-extraction.md)
