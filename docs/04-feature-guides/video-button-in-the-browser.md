# Video button in the browser

**Status:** Implemented. Tested in Chromium.

## Overview

A small button **Download** appears on videos in web pages. A click shows the real qualities. To make this fast, TezLoad may look them up before you click.

![List of links and qualities in the browser](../images/popup.png)

## For the user

1. Start the video. The button is at its top right. You can drag it, or move it with the arrow keys.
2. Click it and choose a quality, or a sound.
3. TezLoad asks for the name and folder.

**Hide button on this site** switches it off for one site. The options of the extension have the switches for the button and for looking ahead.

## Inside

```
  page (content.js)      worker (video.js)            TezLoad             yt-dlp
     | video > 5 s, no loop   |                          |                   |
     | probe, ahead --------->| probe_media ------------>| starts ---------->|
     |<------- token ---------|<------ probeId ----------|                   |
     | formats (every s) ---->| media_formats ---------->| "working"         |
     |                        |  after 4 s: also ask about a stream          |
     |                        |  that the browser has noticed                |
     |                        |<----- "ready" -----------|<------ JSON ------|
     | click: list is there   | answer is kept 25 min    |                   |
     | choice --------------->| add_media -------------->| held, question    |
```

**Component diagram**

```
  content.js  --(messages)-->  lib/video.js  -->  lib/app.js  --> host
     |                              |
  shadow root:                 lib/media.js: streams seen by webRequest
  button and list              lib/formats.js: rows for the list
```

**Data flow:** address of the page -> `probeId` -> list of formats -> groups with rows -> chosen ids -> `add_media`.

## Source

| Part | File | Name | Responsibility |
|---|---|---|---|
| Button and list | `extension/content.js` | `place`, `lookAhead`, `openPanel` | What you see |
| Look-up | `extension/lib/video.js` | `startProbe`, `getFormats`, `addMedia` | One look-up for each page |
| Rows | `extension/lib/formats.js` | `groupFormats` | Text of each quality |
| Streams | `extension/lib/media.js` | - | Notices videos in the network traffic |
| App | `tezload/core/browser.py` | `_probe_media`, `_media_formats`, `_add_media` | Runs yt-dlp and pages the answer |

## In the source

The look-up in the browser waits for several things before it begins. From `extension/content.js`:

The function `lookAhead` runs when a video is on the page, checks these conditions, and then asks TezLoad for the qualities:

- The address must be the same as at the last check, so quick scrolling through a feed asks nothing.
- `loop` and short videos are usually ads or decoration.
- `lookedAhead` makes sure that each page is asked about only once.

## Dependencies

yt-dlp in the app. The list is inside a **closed shadow root**: a separate part of the page that the page's own styles and scripts cannot easily touch. All texts are set as text, never as HTML, because a title could contain code.

## Failures

| Situation | Reaction |
|---|---|
| The page does not work, but a stream was seen | The stream is used |
| Protected video | A clear text, and no second try |
| Nothing after 3 minutes | "This is taking too long. Try again later." |
| The extension was updated | "Reload this page" |

**Missing:** a player inside a shadow root of the page, or one that draws without a `<video>` element, gets no button.

## In production

**Privacy:** looking ahead means that the site gets a request without a click. It never happens in private windows, nor when sign-in cookies are allowed, and it can be switched off. At most 20 look-ups are kept; old ones are cancelled.

## Build it

Put a button on a `<video>` first. Then show a fixed list. Then ask the app. Looking ahead comes last, because it makes everything harder to test.

**Tests:** `tests/extension` (Node), `test_video_button_to_finished_video`. **Common mistakes:** a button as normal page element (the page's styles break it); asking again on every click.

---
Previous: [Catch browser downloads](catch-browser-downloads.md) · [All documents](../README.md) · Next: [Download a video](download-a-video.md)
