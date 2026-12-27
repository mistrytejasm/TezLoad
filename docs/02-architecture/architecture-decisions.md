# Architecture decisions

Every choice has a price. This page names both sides. A list of smaller choices with their dates is in
[DECISIONS.md](../DECISIONS.md).

| Decision | Benefit | Price | When another choice would be better |
|---|---|---|---|
| One desktop app instead of client and server | Simple to install, works offline, data stays on the PC | No remote control from a phone | When several devices should share one list |
| Python | Short code, quick changes | Larger package and slower than C++ | When every megabyte or CPU cycle counts |
| One asyncio loop for all downloads | No locks, no races between downloads | One slow function would stop all downloads | When the work is computing, not waiting |
| Engine on its own thread | The window never freezes | Data must be copied between the threads | In a program without a window |
| Copies in events, not shared objects | Neither side can disturb the other | Some extra memory and time | With very many events in a second |
| SQLite with `synchronous = FULL` | A power cut never leaves wrong positions | More waiting for the disk | When data can be loaded again easily |
| Write parts directly into one file | No joining at the end, no double space | The file must support writing at any place | When the parts come from different PCs |
| Take half of the largest part when a connection is free | All connections work until the end | More requests | When a server counts requests |
| HTTP/1.1 only | Each part really has its own connection | No benefit from HTTP/2 | When one connection is already fast |
| yt-dlp as a separate program | Its crash or update does not touch the app | Slower start, talking through text | When only one site must be supported |
| A pipe instead of a local web port | Websites cannot reach the app | A helper program is needed | When other PCs should connect |
| Own cookie code instead of httpx's | A cookie never reaches a wrong site | More code to test | When no cookies are used |
| No DRM, paywall or login bypass | Legal and honest | Some videos do not work | Never |

## How one decision leads to the next

```
  "the window must never freeze"
        |
        v
  engine on its own thread ----> copies in events
        |
        v
  one asyncio loop ------------> no locks between downloads
        |
        v
  FTP and flushing would block it --> helper threads
        |
        v
  yt-dlp may crash or hang --------> its own process
```

## Two decisions in detail

### Why save positions every second, and in this order?

The bytes are in a file, the positions in a database. Both can be lost separately in a power cut. If the database said "50 MB are
done" but only 49 MB had reached the disk, the file would have a hole that nobody notices. So the order is fixed: first the
file is forced onto the disk, then the position is saved. After a crash, the database may know too little, but never too much.
Loading one second again is cheap; a damaged file is not.

### Why does the browser keep the download until the app says yes?

The extension could cancel the browser's download at once and hope that the app takes it. If the app were closed, the file would be
lost. So the extension only pauses it. Without a clear "accepted" within 5 seconds, the browser continues as if TezLoad did not
exist. The user never loses a download, whatever breaks.

---
Previous: [Component architecture](component-architecture.md) · [All documents](../README.md) · Next: [URL processing](../03-core-components/url-processing.md)
