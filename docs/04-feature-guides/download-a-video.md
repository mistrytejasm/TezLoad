# Download a video

**Status:** Implemented. Listed above 1080p, but no download above 1080p was tested.

## Overview

You paste the address of a page, see the qualities that the site really offers, and get one file with picture and sound. Playlists and subtitles work too.

![Qualities of a video](../images/video.png)

## For the user

1. **Get video** (Ctrl+Shift+V), paste the page link, **Find video**.
2. Choose a quality. The groups are "Video + audio", "Video only (sound is added for you)" and "Audio only".
3. Under **Extras**: subtitles, preview picture, title and artist.
4. **Download now**.

For a **playlist**, tick the videos and choose one rule, such as "Up to 1080p". The first starts at once, the others wait in the main queue.

## Inside

```
  VideoDialog --probe_media--> Engine --> yt-dlp --> MediaInfo --> list
      |
      | add_media(info, options)
      v
  Engine.add_media: one Download of kind "media" for each video
      |
      v
  MediaTransfer:  yt-dlp loads --> ffmpeg joins --> ffprobe checks --> final name
```

The sequence of the download itself is in [Video download](../03-core-components/video-download.md), the look-up in [Metadata extraction](../03-core-components/metadata-extraction.md).

**Data flow:** page address -> `MediaInfo` -> the user's choice -> `MediaOptions`, saved as JSON in `downloads.media_options` -> arguments for yt-dlp -> file.

## Source

| Part | File | Name | Responsibility |
|---|---|---|---|
| Window | `tezload/ui/video_dialog.py` | `VideoDialog` | Three pages: start, wait, result |
| Best sound | `tezload/ui/formats.py` | `audio_choices` | Which sound fits the picture |
| Look-up | `tezload/media/probe.py` | `probe_media` | Ask yt-dlp |
| Adding | `tezload/core/engine.py` | `Engine.add_media` | Create the downloads |
| Work | `tezload/media/media_task.py` | `MediaTransfer` | Load, join, check |

## In the source

**In the source:** `audio_choices` in `tezload/ui/formats.py`.

It sorts all sounds. In this order it prefers: the original language, a known size, the main sound of the site, a sound without changed loudness (DRC), the same family as the video (MP4 or WebM), and a higher bit rate.

A "video only" quality needs a sound. The best one that fits the file type comes first, so that joining needs no conversion. Conversion would take long and lose quality.

## Dependencies

| Tool | Why | Without it |
|---|---|---|
| yt-dlp | Knows the sites | No videos |
| Deno | Some sites need JavaScript | Those sites fail |
| ffmpeg, ffprobe | Join and check | No separate picture and sound |

## Failures

| Situation | Reaction |
|---|---|
| Protected (DRM) or live | Refused with a clear text |
| The site has changed | "Update the video tools": [Video tool updates](video-tool-updates.md) |
| The chosen quality is gone | An error, never silently another quality |
| One video of a playlist fails | The others go on |

**Missing:** no choice of a part of a video, no recording of live streams, no saving of the whole playlist as one job.

## In production

Joining needs about twice the space for a short time, and disk speed more than CPU. Converting sound needs CPU. Only download what you may: see the [legal notes](../../README.md#licence-and-legal-use).

## Build it

1. Call yt-dlp with `--dump-single-json` and print the formats.
2. Show them in groups.
3. Download two chosen ids and let yt-dlp join them.
4. Read the progress lines, then add pause, then the final check.

**Tests:** `tests/integration/test_media.py`, `tests/unit/test_formats.py`, `test_playlist`. **Common mistakes:** building one command text instead of a list; believing yt-dlp's exit code without looking at the file.

---
Previous: [Video button in the browser](video-button-in-the-browser.md) · [All documents](../README.md) · Next: [Audio only](audio-only.md)
