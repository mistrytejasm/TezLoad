# Audio only

**Status:** Implemented.

## Overview

Take only the sound of a video, for example a lecture. The original sound is kept if you want; it can also be converted.

## For the user

1. **Get video**, paste the link, **Find video**.
2. Choose a line under **Audio only**.
3. **Sound file**: "Keep the original (best)", or convert to MP3, M4A, FLAC or WAV.
4. Optional: **Save title and artist in the file** and the preview picture.

| Choice | Good for |
|---|---|
| Original | Best sound, smallest file, no waiting |
| MP3, M4A | Old players |
| FLAC, WAV | Editing. The file gets much larger, but the sound does not get better |

**Why not better?** The site has already thrown away parts of the sound to save space. Converting cannot bring them back. It is like a photocopy on expensive paper.

## Inside

```
  audio stream of the site
        |
        v
  yt-dlp loads it ---- original ----------------------------> song.m4a / song.webm
        |
        `-- convert --> ffmpeg --> song.mp3 --> ffprobe: right codec? --> finished
```

**Sequence:** the same as for a video, but the options have `audio_only` and perhaps `convert_audio`. The file goes to the folder of the category "Music".

**Data flow:** `MediaOptions(audio_only=True, convert_audio="mp3")` -> arguments `--extract-audio --audio-format mp3` for yt-dlp -> sound file.

## Source

| Part | File | Name |
|---|---|---|
| Choice | `tezload/ui/video_dialog.py` | `VideoDialog._show_sound`, `options` |
| Is it lossless? | `tezload/ui/formats.py` | `is_lossless` |
| Check of the choice | `tezload/media/media_task.py` | `_check_options` |
| Check of the file | `tezload/media/media_task.py` | `_verify` |

## In the source

**In the source:** `MediaTransfer._check_options` in `tezload/media/media_task.py`.

It accepts only the known sound types, at most two qualities (a picture and a sound), and names that are not empty.

The options are checked again in the engine, although the window offers only good ones. They can also come from the browser or from an imported list.

## Dependencies

yt-dlp and ffmpeg. The ffmpeg build is the LGPL one, which contains an MP3 encoder.

## Failures

| Situation | Reaction |
|---|---|
| The video has no sound | A text in the window |
| Unknown sound type | "This audio type is not supported" |
| The result has another codec than wanted | The download fails instead of pretending |

**Missing:** no choice of the bit rate for converting.

## Build it

Add one option to your video download and choose the audio format. Test with a short local file. **Common mistake:** naming a file `.mp3` without converting it.

**Tests:** `test_audio_only` in `tests/integration/test_media.py` and in `tests/ui/test_dialogs.py`.

---
Previous: [Download a video](download-a-video.md) · [All documents](../README.md) · Next: [Progress window](progress-window.md)
