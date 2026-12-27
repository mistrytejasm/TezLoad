# Message protocol, version 1

Extension <-> host: 4-byte native-order length + UTF-8 JSON on stdin/stdout.
Host <-> app: the same shape, on a named pipe (Windows) or a Unix socket (Ubuntu) of the current user.
Limits: 8 MiB for a request, 1 MiB for a reply.

```
  extension                    tezload-host                     TezLoad
     |  request (JSON)             |                               |
     |---------------------------->| size, JSON, type, fields      |
     |                             |------------------------------>| the same checks again
     |                             |                               | engine does the work
     |                             |<------------------------------|
     |<----------------------------| same id?                      |
     |                             |                               |
     |  not running: "app_not_running"     4 s without an answer: "timeout"
```

## Envelope
Request: `{"v":1, "type":"...", "id":"<1-64 chars>", ...fields}`
Success: `{"v":1, "id":"<same>", "ok":true, "data":{...}}`
Failure: `{"v":1, "id":"<same>", "ok":false, "error":{"code":"...", "message":"..."}}`

## Requests
| type | Fields (? = optional) | data in the reply |
|---|---|---|
| `hello` | `extVersion`, `browser` | `appVersion`, `protocol` |
| `add_download` | `url`, `referrer?`, `fileName?`, `mime?`, `size?`, `userAgent?`, `cookies?`, `private?`, `sentAt?` | `accepted` |
| `add_links` | `links`: up to 5000 of `{url, text?}`, `referrer?`, `userAgent?`, `cookies?`, `private?`, `chosen?` | `count` |
| `probe_media` | `url`, `title?`, `referrer?`, `userAgent?`, `cookies?` (only after the user allowed it), `private?` | `probeId` |
| `media_formats` | `probeId`, `page` (from 0) | `state` (`working`, `ready`, `failed`), `title`, `formats`, `page`, `pages` |
| `cancel_probe` | `probeId` | none |
| `add_media` | `probeId`, `formatIds` (1 to 2), `audioOnly?`, `convertAudio?` (`mp3`, `m4a`, `flac`, `wav`) | `accepted`, `asking` (the user must confirm it in the app) |
| `get_settings` | none | `captureEnabled` |
| `status` | none | `active`, `queued`, `speed` |

`accepted: true` means the app now owns the download, so the browser copy may be cancelled.
The app answers as soon as the request is safely stored. It does not wait for the user to finish
the dialog, so a slow user can never make the browser time out.
Cancelling that dialog drops the download, exactly like cancelling it in a browser.

`cookies` items: `{name, value, domain, path, secure?, httpOnly?, expirationDate?}`. Memory only, with one exception:
yt-dlp can read cookies only from a file, so for a video they are in a private file while yt-dlp runs.
It is deleted right after, and again at the next start in case of a crash.

## A download from the browser, step by step

```
  extension                 host                  app
     | hello                 |                     |
     |---------------------->|-------------------->|
     |<-- appVersion --------|<--------------------|
     |                       |                     |
     | add_download          |                     |
     |---------------------->|-------------------->| checks the message
     |<-- accepted: true ----|<--------------------| owns it from now on
     |                       |                     |
     | no answer in time, or an error: the browser keeps the download
```

## Error codes
`bad_request`, `unsupported_version`, `unsupported_type`, `unsupported_url`, `too_large`,
`app_not_running`, `timeout`, `not_found`, `protected`, `internal`

| Code | When |
|---|---|
| `bad_request` | Not JSON, a field is missing or has a wrong type, or an unknown quality |
| `unsupported_version`, `unsupported_type` | `v` is not 1, or the type is not in the table above |
| `unsupported_url` | The link does not follow the rules below, or the app cannot use it |
| `too_large` | The request or the reply is over the limit |
| `app_not_running` | The host cannot reach the app |
| `timeout` | The app did not answer the host in 4 seconds, or the request was too old (`sentAt`) |
| `not_found` | The app does not know this `probeId`, or its list is not ready |
| `protected` | The video has copy protection |
| `internal` | Everything else |

A reply has the id `""` when the request had no usable id.

## Rules
- Unknown extra fields are ignored. Unknown types get `unsupported_type`.
- URLs must be `http`, `https`, `ftp` or `ftps`, have a host, and be at most 32,768 characters.
- Error messages never contain cookies or full URLs.
- If no reply arrives in 5 seconds, the extension resumes the browser's own download.
- The host handles up to 32 messages at the same time.
- The app keeps up to 20 look-ups for at most 30 minutes. A new one can end older ones.

## Details
- `media_formats.formats` items: `{id, group: "both"|"video"|"audio", ext, height, width, fps,
  videoCodec, audioCodec, hdr, bitrate, size, sizeIsGuess, language, note}`; missing values are `null`.
  When `state` is `failed`, the reply also has `code` and `message`. Ask again about every second while
  the state is `working`. A page has up to 100 formats. For a playlist, only the first video is looked up.
- `private: true` means a private window. The app keeps such a download only in memory: it is not in the
  database, not in exports, and gone when the app closes.
- `sentAt` is the time in milliseconds since 1970. The app refuses a download that waited longer than
  3.5 seconds, because the browser then continues by itself.
- `chosen: true` means that the user already picked these links, so the app does not ask again.
- `captureEnabled` is the main switch in the app. Site, type and size rules live only in the
  extension's own options.
- The app also accepts `{"type":"show"}` on the pipe from a second copy of itself. The native host
  must refuse to pass on any type that is not in the table above.
