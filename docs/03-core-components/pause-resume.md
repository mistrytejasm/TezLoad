# Pause and resume

To pause is easy: stop loading. To resume **correctly** is hard, because hours can lie between the two. The file on the server may have changed, the link
may have expired, or the PC may have crashed.

## What must be remembered

| What | Where | Why |
|---|---|---|
| The bytes | `NAME.tezpart`, next to the final file | They are the work done |
| Position of each part | Table `segments` | Where to continue |
| Size, ETag, Last-Modified | Table `downloads` | Is it still the same file? |
| Cookies, login | Only in memory | Secrets are never saved in the database |

## Pause

```
  window          Engine         DownloadManager       task of the download
    | pause(5)      |                  |                        |
    |-------------->| pause(5) ------->| lock for number 5      |
    |               |                  | job.cancel() --------->| CancelledError at the next "await"
    |               |                  |                        | connections are closed
    |               |                  |                        | save(): flush, then positions
    |               |                  |                        | status --> paused
    |               |                  |<------- ended ---------|
    |<------------------- event StatusChanged(paused) ----------|
```

**In the source:** `DownloadManager._stop` in `tezload/core/manager.py`.

It cancels the task of the download, waits until it has really ended, and sets a download that had not started yet to "paused".

`cancel()` is a request, not a hard stop. The task gets a `CancelledError` where it waits, and its `finally` blocks still run. That is why the last bytes are
saved. The manager waits for the end, so nobody can start the download again while the old task still writes.

## Resume

```
  resume(5)
     |
     v
  part file there, with the right size, and the saved parts fit? -- no --> start from zero
     | yes                                                      (drive missing? --> error, keep progress)
     v
  probe: size, ETag, Last-Modified now
     |
     v
  the same as saved? -- no --> FileChanged: stop and ask the user
     | yes
     v
  the server still allows parts? -- no --> error, progress stays
     | yes
     v
  each part: GET with  Range: bytes=POS-END   and   If-Range: ETAG
     |
     +-- 206, right place, same file --> write on
     +-- 200 or 416, something differs --> FileChanged
     `-- wrong place, or cut off --> wait and try again
```

**In the source:** `SegmentMap.restore` in `tezload/engine/segments.py`.

It sorts the saved segments by their start and walks through them: each must begin exactly where the last one ended, and its position must lie inside. At the end, the size of the file must be reached.

Saved data can be damaged too. So the map is only accepted if its parts cover every byte exactly once, without gaps and overlaps. Otherwise the
download starts from zero, which is slow but correct.

## Is it still the same file?

- An **ETag** is a short text that a server gives to one version of a file. A new version gets a new one.
- **Last-Modified** is the date of the last change.

**In the source:** `same_validators` in `tezload/engine/http_task.py`.

It compares old and new ETag, and old and new date, as far as both are known. All pairs must be equal.

A weak ETag begins with `W/`. It means "about the same", which is not good enough for `If-Range`, so there it is not sent. If something was saved, but the server
now sends nothing to compare, the answer is "not the same". When in doubt, TezLoad asks.

**The gap:** some servers send neither ETag nor date. Then only the size can be compared. If you know the checksum of the file, enter it:
[Checksum](../04-feature-guides/checksum.md).

## After a crash

```
  time --->
  bytes in the file      ####################################
  forced to the disk     ##############################
  saved position         ##########################
                                                   ^
                                               power cut

  after the restart: continue at the saved position. A few bytes are loaded twice, none is missing.
```

When TezLoad starts, every download that was "running" becomes "paused". You decide when it continues.

## Expired links

Many sites give links that work only for some hours. The server then answers 403, 404 or 410. If bytes are already saved, the error is `link_expired`, and the
window offers **Give a new link**. See [the guide](../04-feature-guides/refresh-an-expired-link.md).

## Videos and FTP

- **Videos** are different: yt-dlp keeps its own part files in a folder, and does not force them to the disk. After a power cut a half-finished video can be damaged.
  See [Video download](video-download.md).
- **FTP** compares size and date, because it has no ETag. It continues with one connection.

## Failures

| Situation | What the user sees |
|---|---|
| Server cannot resume | "Can resume: No". After a pause it starts from zero |
| The USB drive is gone | "The drive of this download is not connected". Nothing is thrown away |
| Only the part file was deleted | The download starts from zero |
| Pause during the last renaming | The download is finished anyway |
| App restarted, and the file needs cookies | The server refuses it. Send it from the browser again |

## Tests

`test_a3_pause_and_resume_10_times`, `test_pausing_at_random_moments_is_always_safe`, `test_a4_file_is_flushed_before_positions_are_saved` and
`test_a6_changed_file_is_never_joined` in `tests/integration/test_http.py`. `tests/integration/test_cli.py` kills a real process and continues.

**Common mistakes when you build this:** saving the position before the flush; trusting `200` to a range request and writing the whole file into the middle; not
waiting for the old task before a new one starts.

---
Previous: [Download engine](download-engine.md) · [All documents](../README.md) · Next: [Download manager](download-manager.md)
