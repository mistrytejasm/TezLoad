# Catch browser downloads

**Status:** Implemented. Tested in Chromium. Real Chrome and Brave: NOT TESTED.

## Overview

You click a download on a website, and TezLoad takes it over from the browser. No copying of links, and files that need your login work too.

## For the user

1. Click a download. TezLoad asks for name and folder.
2. **Download now**, **Add to queue**, or **Do not download**.
3. Hold **Alt** during the click, and the browser keeps this one.

![Question for a download from the browser](../images/from-browser.png)

| Setting | Where |
|---|---|
| Catch downloads or not | Popup of the extension, or Settings > Browser |
| Only some sites, types or sizes | Options of the extension |
| Do not ask before each one | Settings > Browser |

## Inside

```
  website     Chrome           extension           host        TezLoad
    | click      |                 |                 |            |
    |----------->| onCreated ----->|                 |            |
    |            |                 | rules allow it? |            |
    |            |<---- pause -----|                 |            |
    |            |                 | get_settings -->|----------->|
    |            |                 |<--- "on" -------|------------|
    |            |                 | cookies of this site         |
    |            |                 | add_download -->|----------->| saved as "held"
    |            |                 |<-- accepted ----|------------|
    |            |<- cancel, erase |                 |            | question to the user
    |            |                 |                 |            |
    |            |   any problem, or 5 s over:       |            |
    |            |<---- resume ----|                 |            |
```

**Why "held"?** The app must answer within seconds, but a person may need minutes. So the app first stores the download and says "accepted". It then waits, marked as `held`, and no queue may start it.

**Data flow:** `DownloadItem` of Chrome -> message with link, name, size, cookies -> `Download` + `RequestContext` -> database (without cookies).

## Source

| Part | File | Name | Responsibility |
|---|---|---|---|
| Decision | `extension/lib/capture.js` | `handle`, `offer`, `recover` | Pause, offer, give back |
| Rules | `extension/lib/rules.js` | `rulesAllow` | Site, type, size |
| Cookies | `extension/lib/cookies.js` | `cookiesFor` | Only those for this link |
| Alt key | `extension/click.js` | - | "Let the browser do it" |
| Answer | `tezload/core/browser.py` | `BrowserRequests._add_download` | Store and ask |
| Question | `tezload/ui/main_window.py` | `_queue_question` | One after the other |

## In the source

**In the source:** `rulesAllow` in `extension/lib/rules.js`.

It answers one question: may this download be taken?

The order matters: a blocked site always wins, then an allowed site, and only then type and size. A size that is not known does not stop a download.

**In the source:** `BrowserRequests._add_download` in `tezload/core/browser.py`.

1. Is the message too old? Refuse it.
2. Make a safe name, and choose category and folder.
3. Add the download. If the user wants to be asked, it is held back and does not start.
4. Answer "accepted" at once, and open the question or start the download.

`sentAt` protects against downloading twice. If the PC was so busy that the message arrives after 3.5 seconds, the browser has probably already gone on, so the app says no.

If the browser does not know the size, the app asks the server itself, for at most 3 seconds, and then opens the window anyway. A later answer is added with `LinkChecked`.

## Dependencies

`chrome.downloads`, `chrome.cookies`, native messaging. Without the cookies, files behind a login would answer 403.

## Failures

| Situation | Reaction |
|---|---|
| TezLoad is closed or too slow | The browser downloads the file |
| The extension is stopped in the middle | `recover()` continues the paused download |
| The download came from a form (POST) | The browser keeps it |
| Private window | Works, but nothing is saved: [Private windows](private-windows.md) |

**Missing:** links that a page makes itself (`blob:`) stay in the browser, because their content exists only there.

## In production

The message with cookies goes only to a pipe of the same user. The host checks its size and content before the app sees it.

## Build it

1. An extension with `chrome.downloads.onCreated` that only logs.
2. Pause and continue the download.
3. A native host that answers "yes".
4. The time limit, then the memory of paused downloads.
5. The real app behind the host.

**Tests:** `tests/extension/worker.test.mjs`, `tests/e2e/test_browser_to_file.py`. **Common mistakes:** forgetting "Save as" (the browser waits for `suggest()`); cancelling first and asking later.

---
Previous: [Add a link](add-a-link.md) · [All documents](../README.md) · Next: [Video button in the browser](video-button-in-the-browser.md)
