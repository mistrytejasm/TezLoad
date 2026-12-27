# Download engine

This is the heart of TezLoad: from "I have a link" to "the file is on the disk". The code is in `tezload/engine`.

**The problem:** many servers limit the speed of each connection. A file of 1 GB at 2 MB/s needs over 8 minutes. With 8 connections that each load
another part of the file, it can be 8 times faster. If the server does not limit, more connections do not help: see the measurements in
[Performance](../05-system-design/performance.md).

## The whole way

```
  HttpTransfer.run()
     |
     v
  saved progress? -- yes --> SegmentMap.restore()
     | no                         |
     v                            v
  probe: GET with "Range: bytes=0-0"         ("send me one byte")
     |
     +-- 206 Partial Content --> size is known, parts are possible
     |        |
     |        v
     |   SegmentMap: up to 32 parts, at least 1 MiB each
     |        |
     |        v
     |   run_workers: one task for each connection
     |
     `-- 200 OK --> the server ignores ranges
              |
              v
         one connection, a cut starts again from zero
     |
     v
  finish(): size right? checksum right? --> rename to the final name --> completed
```

## Step 1: ask for one byte

The usual question for size and name is a HEAD request. Many servers answer it wrongly. So TezLoad asks for the first byte of the file. The
answer shows three things at once: the size, whether parts work, and whether the link works at all.

**In the source:** `probe_once` in `tezload/engine/http_task.py`.

It sends a GET request with `Range: bytes=0-0` and builds a `Probe` from the answer: final address, size, "can be resumed", ETag, date and name. If the server compresses the answer, the size is not trusted and parts are not used.

A good answer looks like this:

```
  HTTP/1.1 206 Partial Content
  Content-Range: bytes 0-0/104857600      <-- first-last/total: 100 MiB
  ETag: "5f3c-a81"                        <-- the "fingerprint" of this version
  Content-Disposition: attachment; filename="course.zip"
```

## Step 2: divide the file

A **segment** is a part of the file with a start, an end, and the position of the next byte.

```
  file of 8 MiB, 4 connections

  byte 0                2 MiB               4 MiB               6 MiB              8 MiB
  |=========>...........|======>............|==============>....|===>..............|
   segment 0             segment 1           segment 2           segment 3
   start  pos      end
```

**In the source:** `SegmentMap.__init__` in `tezload/engine/segments.py`.

Number of parts = the smaller one of "connections" and "size divided by the smallest part (1 MiB)", but at least 1. Each part gets a number, a start, an end, and a position that begins at the start.

`size // min_split` makes sure that a small file is not cut into tiny pieces: a file of 3 MiB gets at most 3 parts. The last segment takes the rest
of the division.

## Step 3: keep all connections busy

Connections are not equally fast. When one is finished, it helps the slowest:

```
  before:   segment 2   |====>...............................|     30 MiB left
                              ^ pos                          ^ end

  after:    segment 2   |====>...............|                     15 MiB left
            segment 4                        |>..............|     15 MiB, new connection
```

**In the source:** `SegmentMap.next_work` in `tezload/engine/segments.py`.

1. Is there an unfinished segment that nobody works on? Take it.
2. Otherwise find the running segment with the most missing bytes.
3. Has it less than 2 MiB left? Then nothing is worth splitting, and the connection ends.
4. Else cut the rest in the middle: the old segment ends there, and a new one begins.

The old connection does not know that its end has moved, and its server still sends more. `accept()` cuts off what is too much. No lock is needed, because
all tasks run on one thread and `next_work` has no `await`: nobody can interrupt it.

A segment that nobody works on, for example after an error, is taken first. So a broken connection never leaves a hole.

## Step 4: load one part

**In the source:** `HttpTransfer._fetch` in `tezload/engine/http_task.py`.

1. Ask for the bytes from the position of the segment to its end.
2. Add `If-Range` with the ETag, or else with the date, so that a changed file is noticed.
3. Check that the answer really begins at the wanted byte.
4. For each piece that arrives: cut it to fit, write it, move the position, and wait if there is a speed limit.
5. The segment is full: done. The answer ends earlier: "temporary" error.

Some details:

- `aiter_raw()` gives the bytes in small pieces as they arrive. Memory use stays the same for a file of 5 MB or 50 GB.
- `write_at` writes directly to the right place of the one part file. **Nothing is joined at the end.**
- Writing and moving `seg.pos` have no `await` between them. If there were one, another task could shorten the segment at exactly that moment.
- `throttle` waits when a speed limit is set.
- If the server ends before the segment is full, `Temporary` leads to another try.

## Step 5: is this really our file?

Before the first byte is written, `_check_part` compares the answer with what is known: right start, right total size, same ETag. If the file has
changed on the server, the download stops. Bytes of two versions must never be joined. The rules are in [Pause and resume](pause-resume.md).

## Step 6: save every second

`_housekeeping` runs next to the connections. Four times a second it sends the progress, and once a second it saves:

**In the source:** `Transfer.save` in `tezload/engine/transfer.py`.

1. Copy the positions of all segments.
2. Flush the file, in a helper thread.
3. Only then store the **copies** in the database.

Why copies? While the disk works, new bytes arrive and the real positions move on. Those bytes are not safe yet.

The order "copy, flush, store" is the most important rule of the whole engine. **Flush** means: force the system to write its memory to the real disk.
[Reliability](../05-system-design/reliability-and-recovery.md) explains why.

## Step 7: finish

**In the source:** `Transfer.finish` in `tezload/engine/transfer.py`.

It compares the size of the part file with the expected size, checks the checksum if the user gave one, and then moves the file to its final name.

`run_to_end` protects the last step: once the renaming has begun, even "Pause" waits until it is recorded.

## Who does what

```
  TaskGroup of one download
     |-- _housekeeping     progress and saving
     |-- _worker 1  --> next_work() --> _fetch() --> next_work() ... --> nothing left, end
     |-- _worker 2  --> ...
     `-- _worker N
```

If one task raises an error that cannot be repaired, the `TaskGroup` stops all others. Several can fail together; `_most_important` chooses the
reason for the user: "file changed" is more important than "connection lost".

## Failures

| What happens | Reaction |
|---|---|
| One connection breaks | That worker waits 1, 2, 4 ... seconds and tries again. The others go on |
| The server allows only two connections | The extra workers stop, the last one always stays |
| Disk full | Checked before the start; later the download fails and keeps its progress |
| Redirect target expired | The original link is asked again |
| Unknown error | "Something went wrong". Only the type and place are logged, because the text could hold the link |

**Missing:** a computer that goes to sleep is not handled in a special way. The connections break and are tried again.

## Dependencies

| Part | Why | Without it |
|---|---|---|
| httpx | Reads the answer in pieces, without blocking | You would write HTTP by hand, or use threads |
| asyncio | Many connections on one thread | One thread for each connection, and locks |
| `SegmentMap` | Knows which byte belongs to whom | Bytes twice, or holes |

## In production

- **Memory:** a few pieces for each connection, never the whole file.
- **CPU:** little without a limit; mostly copying and encryption.
- **Disk:** writing happens on the engine thread. A slow disk can hold up all downloads for a moment. See the [review](../11-improvements/technical-review.md).
- **Large files:** on Windows the file is marked "sparse", so setting its length does not write gigabytes of zeros.

**Source:** `http_task.py`, `transfer.py`, `segments.py`, `retry.py`. **Tests:** `tests/unit/test_segments.py` plays thousands of random splits and
restarts, and checks that every byte is written exactly once. `tests/integration/test_http.py` uses a server that misbehaves on purpose.

**Build it yourself:** [step 6 of the tutorial](../09-build-from-scratch/06-download-engine.md).

---
Previous: [Network and HTTP](network-and-http.md) · [All documents](../README.md) · Next: [Pause and resume](pause-resume.md)
