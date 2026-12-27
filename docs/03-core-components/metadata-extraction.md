# Metadata extraction

**Metadata** is data about a file: title, length, qualities. For a video page it is not enough to ask the server: the page is a program that loads the video in pieces. TezLoad uses **yt-dlp**, a free program that
knows many sites.

## The steps

```
  page address
     |
     v
  check_web()              only http and https
     |
     v
  private_folder()         a new folder for cookies and options, deleted afterwards
     |
     v
  yt-dlp --dump-single-json --flat-playlist ... -- ADDRESS       (at most 180 seconds)
     |          |
     |          +--> Deno, when a site needs JavaScript
     v
  one large JSON text
     |
     v
  media_info()             our own types: MediaInfo, MediaFormat, Subtitle, PlaylistEntry
     |
     +-- protected (DRM)    --> refused
     +-- live stream        --> refused
     +-- nothing found      --> "No video or audio was found on this page"
     v
  list for the window or the extension
```

## Starting yt-dlp safely

**In the source:** `_ask` in `tezload/media/probe.py`.

It makes a private folder, builds the list of arguments, starts yt-dlp with a time limit, and reads its answer as JSON. The important arguments are `--dump-single-json` (only information, no download) and `--flat-playlist` (only the list of a playlist).

- The arguments are a **list**, not one line of text. No shell reads them, so a link with `; rm -rf` in it is only a strange link.
- `--` means: everything after this is an address and not an option. A "link" such as `--exec=...` cannot give commands.
- `--ignore-config` (in `common_args`) makes sure that a yt-dlp settings file of the user changes nothing.
- Cookies and passwords are in a file and not in the command line, because other programs can read the command lines of a PC.

## Three groups

| Group | What it is | Example |
|---|---|---|
| `both` | Picture and sound in one file | 720p MP4 |
| `video` | Only the picture. TezLoad adds a sound | 2160p WebM |
| `audio` | Only the sound | 130 kbit/s M4A |

Why are they separate? Sites save space: ten qualities of the picture can share one sound. The best qualities are therefore almost always "video only".

**In the source:** `_format` in `tezload/media/formats.py`.

It gets one entry from yt-dlp and returns a `MediaFormat`, or nothing if the entry is protected or only a preview picture. Is there no picture? Group "audio". No sound? Group "video". Else "both".

Fields that a site leaves out stay `None`; TezLoad never invents a quality. The **size** is the exact one if the site gives it, else a guess: bit rate x length. The window then says "about".

**Example:** 2000 kbit/s for 600 seconds: 2000 x 1000 / 8 x 600 = 150 MB.

## Titles, pictures, playlists

- **Title:** from the site. For a bare stream that is named like `master`, the title of the browser tab is used.
- **Thumbnail:** not shown in the window. It can be put into the finished file.
- **Playlist:** a list of links with titles. The qualities of each video are looked up when it is downloaded; so you choose one rule for all, such as "up to 1080p".

## Errors

yt-dlp prints technical English. `explain()` compares it with a list of patterns and gives a short text, such as "This video is private". The original is never shown, because it can hold the link. If
nothing fits, the advice is to update the video tools: sites change often, and an old yt-dlp is the most common reason.

## Limits

- It needs seconds to a minute, because a program starts and asks the site several times.
- A site can change today and break it. Only an update of yt-dlp helps.
- Above 1080p, qualities are listed, but no such download was tested.

**Tests:** `tests/unit/test_formats.py`, `test_probe_lists_exactly_the_real_qualities` in `tests/integration/test_media.py`. **Next:** [Video download](video-download.md).

---
Previous: [Progress tracking](progress-tracking.md) · [All documents](../README.md) · Next: [Video download](video-download.md)
