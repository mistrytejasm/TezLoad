# Project overview

**TezLoad** is a download manager: a program that downloads files faster, more safely and in better order than
a browser does. It has a desktop app for Windows and Ubuntu, and an extension for Chrome and Brave.

## Which problem it solves

A browser downloads a file over one connection. When the connection breaks near the end of a large file, you often
start again. There is no queue, no speed limit, and no choice of quality for a video.

| Problem with a normal browser download | What TezLoad does |
|---|---|
| A server gives each connection only a part of its speed | It uses up to 32 connections for one file |
| The PC crashes at 90% | It saves its position every second and continues |
| The link expires after some hours | You give a new link, and the download goes on |
| 200 files must be loaded one by one | Batch links, a queue and a schedule |
| A video has no download button | It lists the real qualities and joins picture and sound |

## The idea in one picture

```
  Browser, one connection:

    server ==============================> file      line breaks at 90%
                                                     --> often start again

  TezLoad, several connections:

    server ==== part 1 ====>  +--------+
           ==== part 2 ====>  |  file  |             line breaks at 90%
           ==== part 3 ====>  | on the |             --> go on from 90%
           ==== part 4 ====>  |  disk  |
                              +--------+
                                  |
                                  v
                        position saved every second
```

## Who it is for

- People with a slow or unstable connection, or with large files.
- People who collect many files, for example course material.
- Developers and students who want to read how such a program works. That is what this documentation is for.

## Compared with Internet Download Manager

IDM is a commercial program for Windows with the same general idea: catch downloads, split them, resume them.
TezLoad is its own work: no code, picture or text comes from IDM. What is different:

- The source can be read, and it is free for noncommercial use.
- It also runs on Ubuntu.
- It refuses copy-protected (DRM) videos on purpose.
- It is young: version 0.1.0. Its extension is not in a store, and its installer has no signature.

## What works today

| Feature | Status | Guide |
|---|---|---|
| Several connections, pause, resume, crash recovery | Implemented | [Download engine](../03-core-components/download-engine.md) |
| Queues, schedule, action when finished | Implemented | [Queues](../04-feature-guides/queues-and-schedule.md) |
| Catch downloads from the browser | Implemented. Tested in Chromium; real Chrome and Brave were not tested | [Guide](../04-feature-guides/catch-browser-downloads.md) |
| Videos and sound with a choice of quality | Implemented | [Guide](../04-feature-guides/download-a-video.md) |
| Website grabber | Implemented | [Guide](../04-feature-guides/website-grabber.md) |
| FTP and FTPS | Partially implemented: one connection, no proxy | [Guide](../04-feature-guides/ftp-downloads.md) |
| Virus scan | Implemented on Windows, not implemented on Ubuntu | [Guide](../04-feature-guides/virus-scan-and-safe-opening.md) |
| Updates of the video tools | Partially implemented: ffmpeg updates are blocked on purpose | [Guide](../04-feature-guides/video-tool-updates.md) |
| Updates of TezLoad itself | Not implemented | [Roadmap](../11-improvements/future-roadmap.md) |
| A log file of the app | Not implemented: messages go only to the error output | [Review](../11-improvements/technical-review.md) |
| macOS, Android, iOS, ARM processors | Not implemented | [Limits](../11-improvements/known-limitations.md) |

## What it will not do

It does not break copy protection, paywalls or logins, and it does not track anybody. These are project rules, not
missing features. You are responsible for what you download: see the [README](../../README.md#licence-and-legal-use).

---
Previous: [Step-by-step guide](step-by-step-guide.md) · [All documents](../README.md) · Next: [Installation](installation.md)
