# Browser integration

How a click in the browser reaches the app. Four parts take turns: extension, native host, pipe, app. The exact messages are in [PROTOCOL.md](../PROTOCOL.md).

## The chain

```
  +----------- browser -----------+     +--- tezload-host ---+     +-------- TezLoad --------+
  | background.js (service worker)|     | host.py            |     | PipeServer (UI thread)  |
  |  chrome.runtime               |     |  checks every      |     |  checks again           |
  |   .sendNativeMessage() -------|---->|  message --------- |---->|   |                     |
  |                               |stdin|                    |pipe |   v                     |
  |                               |     |                    |     |  BrowserRequests        |
  |  answer <---------------------|<----| <------------------|<----|  (engine thread)        |
  +-------------------------------+     +--------------------+     +-------------------------+
     patience: 5 s                        patience: 4 s              refuses after 3.5 s
```

The times get shorter from left to right on purpose. If the app is slow, the host answers "timeout" first, and the extension still has a second to continue the browser's download. A request that arrives late is refused by the app.
So a file is never loaded by both.

## A message

```
  +--------+----------------------------------------------------------+
  | 4 bytes| {"v":1,"type":"add_download","id":"...","url":"https..."} |
  | length | UTF-8 text (JSON)                                         |
  +--------+----------------------------------------------------------+
```

Why the length? A pipe is a stream of bytes without marks between messages. The reader must know where one ends.

**In the source:** `FrameBuffer.next` in `tezload/ipc/framing.py`.

It reads the first 4 bytes as the length. Is it above the limit? Error. Is the message complete? Then it is cut off the front and returned.

If the bytes of a message are not all there yet, the method returns `None`, and the caller tries again later. A length above 8 MiB is refused, so nobody can fill the memory.

## Catching a download

**In the source:** `handle` in `extension/lib/capture.js`.

The steps:

1. Skip it if the download cannot be taken, the site is blocked, or it came from a sent form.
2. Write its number to `paused`, and set an alarm for 30 seconds.
3. Pause the download in the browser.
4. Ask TezLoad, and wait only a limited time.
5. Clear "yes": remove it from the browser. Anything else: the browser continues.
6. Delete the number from `paused`.

**The one rule:** without a clear "accepted", the browser keeps the file. `accepted` starts as `false`. An error, a timeout or a "no" leaves it so, and `giveBack` lets the browser continue.

Before the pause, the number is written to `paused`. Why? Browsers may stop an extension at any moment. If that happens now, the download would stay paused for ever. So when the extension wakes up, `recover()` finds the number
and continues the download. An alarm wakes it after 30 seconds.

**What is never taken:** downloads from a sent form (POST), because asking a second time could repeat an order.

## Only our extension, only this user

| Border | Protection |
|---|---|
| Website to extension | A page cannot send messages to the worker. The script inside the page may ask only for a short list of actions (`FROM_CONTENT`) |
| Another extension to host | The browser starts the host only for our extension ID (`allowed_origins`) |
| Another user of the PC to the app | The pipe belongs to one user, and the client checks who serves it |
| Damaged message | `validate_request` in the host **and** in the app |

## How the browser finds the host

- **Windows:** a key in the registry under `HKEY_CURRENT_USER` names a small JSON file, `com.tezload.host.json`. It holds the path of the host and the allowed extension.
- **Ubuntu:** the same JSON file lies in the settings folder of each browser.

The installer writes this. **Repair browser connection** writes it again (`ipc/registration.py`).

The ID of an extension that is loaded as a folder normally depends on the path of the folder. The `key` in `manifest.json` keeps it the same everywhere.

## The service worker forgets

A Manifest V3 extension has no program that always runs. The browser stops it after about 30 seconds without work, and all variables are lost. So everything that matters is in `chrome.storage.session`:

**In the source:** `update` in `extension/lib/state.js`.

It reads the old value, calculates the new one, and stores it, as one step in a line of steps.

`inOrder` lets the changes happen one after the other, so two events cannot overwrite each other's result.

## Failures

| Situation | What happens |
|---|---|
| TezLoad is closed | The browser downloads the file itself. The extension does not start the app |
| The host is not registered | The popup says that TezLoad is not connected |
| The app is updated and the extension is not | Both speak version 1 of the protocol. Another version is refused |
| The browser comes from Snap or Flatpak | It cannot start the host. Not solvable from our side |

**Tests:** `tests/extension` (Node), `tests/integration/test_pipe.py`, and `tests/e2e` with a real Chromium. Real Chrome and Brave: NOT TESTED.

**Common mistakes when you build this:** printing something to stdout in the host (it damages the messages; Windows also changes line breaks unless the stream is binary); keeping
state in variables of the worker; cancelling the browser's download before the app has said yes.

---
Previous: [Video download](video-download.md) · [All documents](../README.md) · Next: [User interface](user-interface.md)
