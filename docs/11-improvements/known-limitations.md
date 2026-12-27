# Known limitations

## Four kinds of limits

```
  Does it work?
     |
     +-- yes, and a test has seen it ----> not on this page
     |
     +-- maybe, nobody has tried --------> "What was never tried"
     |
     +-- no
          |
          +-- on purpose (DRM) ----------> stays like this
          |
          `-- not built yet -------------> see the roadmap
```

## What does not work

| Area | Limit | Reason |
|---|---|---|
| Systems | No macOS, Android, iOS, no ARM | Never built |
| Ubuntu | Snap and Flatpak browsers cannot connect | They are shut off from other programs |
| Browsers | No Firefox | Another kind of extension is needed |
| Videos | Protected and live videos are refused | Protected: on purpose. Live: not built |
| Videos | The speed limit counts for each one | yt-dlp has its own limit |
| Videos | A half-finished video can be damaged by a power cut | yt-dlp does not force its parts to the disk |
| Tools | ffmpeg cannot be updated in the app | The project has a new owner that nobody has checked |
| FTP | One connection, not through a proxy, no SFTP | Not built |
| Logins | No Digest or NTLM | Not built |
| Virus scan | Not on Ubuntu | Uses Microsoft Defender |
| Grabber | No pages that need JavaScript | It reads only HTML |
| App | No log file, no news about new versions | Not built |
| Window | Size and columns are not remembered | Not built |
| Installer | No signature | Costs money |
| Schedule | Does not wake the PC | Not built |
| Import | Without settings, queues and progress | Not built |
| Languages | The extension is only in English | Not built |

## What was never tried (NOT TESTED)

- Real Chrome and real Brave. Chromium was used.
- The right-click menu and private windows in a real browser.
- A real Ubuntu desktop. A virtual screen in Docker was used.
- A real sleep and shutdown after a queue.
- Losing the Wi-Fi and closing the lid of a real laptop.
- Installing on a new Windows account, and uninstalling while TezLoad runs.
- Videos above 1080p.
- A real screen reader.
- Hindi and Gujarati texts with a native speaker.
- A test over two hours with the present version.

The list for a person is in [MANUAL_TESTS.md](../MANUAL_TESTS.md).

## Unknown

Questions that the source cannot answer:

- How much of the code the tests cover. It was never measured.
- How TezLoad behaves with hundreds of thousands of downloads in the list.
- Memory use after many days.
- Which video sites work. This depends on yt-dlp and changes every week.

---
Previous: [Technical review](technical-review.md) · [All documents](../README.md) · Next: [Future roadmap](future-roadmap.md)
