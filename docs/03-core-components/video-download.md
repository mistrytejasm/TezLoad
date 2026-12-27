# Video download

A video is often not one file but hundreds of small pieces, with picture and sound apart. yt-dlp loads them, ffmpeg joins them, and TezLoad watches over both. The code is `tezload/media/media_task.py`.

## The steps

```
  MediaTransfer.run()
     |
     v
  find_tools()                      yt-dlp, Deno, ffmpeg, ffprobe
     |
     v
  _open_folder()                    "Title [12 hex digits].tezpart", new or from before
     |
     v
  yt-dlp  ----- lines of text ----> _line() --> progress, status
     |      loads picture, then sound
     v
  ffmpeg (started by yt-dlp)        joins, converts, adds subtitles      status "merging"
     |
     v
  _verify() with ffprobe            picture? sound? right height?
     |
     v
  _move()                           force to disk, final name, delete the folder
```

## Talking with another program

TezLoad cannot look into yt-dlp. It asks it to print lines in a fixed form and reads them:

```
  TEZLOAD-INFO  {"title": "River walk", "duration": 754, ...}
  TEZLOAD-PARTS [{"format_id": "137", "height": 1080}, {"format_id": "140"}]
  TEZLOAD-DOWN  "137" {"status": "downloading", "downloaded_bytes": 1048576, ...}
  TEZLOAD-FILE  {"filepath": "...media.mp4"}
```

**In the source:** `MediaTransfer._line` in `tezload/media/media_task.py`.

It looks at the mark at the beginning of the line and passes the data to the right place: progress, or the name of the finished file.

Lines without the mark are normal messages. Only lines that begin with `ERROR:` are kept, to explain a failure. A line in an unexpected form is ignored: the final check decides, not the messages.

## Pause and resume

Pausing ends yt-dlp and all its helpers. The pieces stay in the folder, next to a note `tezload.json`: the chosen quality, the exact sizes, and which parts are complete. At the next start, TezLoad

1. continues only if the choice is still the same,
2. deletes what may be half converted (`_tidy`),
3. compares the sizes. If the site now has another version, it starts from zero.

## No program may stay behind

yt-dlp starts Deno and ffmpeg. If TezLoad ended only yt-dlp, the others would go on and lock files.

```
  Windows: job object                     Ubuntu: process group + guard
  +----------------------------+          +----------------------------------+
  | yt-dlp --> ffmpeg          |          | guard (sh) waits at a pipe       |
  |        `-> Deno            |          | yt-dlp --> ffmpeg, Deno          |
  +----------------------------+          +----------------------------------+
  TezLoad ends --> Windows ends all       TezLoad ends --> the pipe closes --> guard ends all
```

This works even when TezLoad crashes (`test_tools_end_when_the_app_crashes`).

**In the source:** `running` in `tezload/media/process.py`.

It starts the program inside a **job object** (Windows) or a process group (Ubuntu). When the block ends, for any reason, the program and all its helpers are ended, and the function waits until they are really gone.

## Trust, but check

A site can promise 1080p and send 360p. ffprobe looks at the finished file: are the wanted streams there, and does the height fit? If not, the download fails with a clear text and does not say
"completed".

## Speed limit

yt-dlp gets the limit when it starts. When the user changes it by more than 20%, yt-dlp is ended and started again; it continues with its pieces. With several videos at once, the limit counts for each one. That is a known
weakness.

## Failures

| Situation | Reaction |
|---|---|
| A piece is missing | Error, never a silently shorter video (`--abort-on-unavailable-fragments`) |
| Copy protection | "This video is protected and can't be downloaded" |
| Quality no longer offered | "The site no longer offers this quality" |
| Not enough space | Checked first; joining needs about twice the size |
| Power cut | Part files may be damaged, because yt-dlp does not force them to the disk. Restart the download |

**Tests:** 30 tests in `tests/integration/test_media.py` with the real tools and a local server.

---
Previous: [Metadata extraction](metadata-extraction.md) · [All documents](../README.md) · Next: [Browser integration](browser-integration.md)
