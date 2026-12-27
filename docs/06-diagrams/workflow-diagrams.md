# Workflow diagrams

What happens step by step, with the decisions.

## 1. A link

```
  link --> trim, add https:// --> valid? --no--> error text
                                    | yes
                                    v
                          take the login out
                                    |
                                    v
                          ask for one byte
                             |            |
                          answer       no answer --> can still be added
                             |
                             v
                   web page? --yes--> offer: look for a video
                             | no
                             v
                    name, size, folder --> window
```

**Explanation.** A link that cannot be checked now may work later, so it is not refused.

## 2. Look-up of a video

```
  page address --> yt-dlp --> error? --yes--> readable text
                                 | no
                                 v
                     playlist? --yes--> list of videos + one rule for all
                                 | no
                                 v
                     protected or live? --yes--> refused
                                 | no
                                 v
                     groups: both / video only / audio only
```

**Explanation.** See [Metadata extraction](../03-core-components/metadata-extraction.md).

## 3. Parallel parts

```
  file |-----------------------------------------------|
  start|  A ->      |  B ->      |  C ->      |  D ->   |

  A is ready first. The largest rest is C:

       |############|##B->       |#C->  | A ->|##D->   |
                                        ^ half of C's rest
```

**Explanation.** A free connection takes half of the largest rest, if that rest is at least twice 1 MiB.

## 4. Putting the parts together

```
  many programs:  part1 + part2 + part3 --copy--> file       (double space, extra time)

  TezLoad:        one file; every part writes at its own place

                  0        2M        4M        6M       8M
                  |AAAA....|BBBBBB...|CCC......|DDDDDDD.|
                       ^ write_at(pos, bytes)
                  all full --> flush --> rename. Nothing is joined
```

**Explanation.** For videos it is different: ffmpeg really joins picture and sound, because they are mixed in the final file.

## 5. Progress

```
  bytes --> position moves --> every 0.25 s: event --> model --> every 0.25 s: paint
              (often)              (4 a second)                   (all rows together)
```

**Explanation.** Two brakes: one in the engine, one in the window.

## 6. Errors

```
  exception
     |
     +-- Temporary ------> wait, try again ---- 8 failures in a row --> failed
     |
     +-- LinkRefused ----> already some bytes? --yes--> "link expired"
     |                                         --no---> failed
     |
     +-- FileChanged ----> stop, ask the user: restart or keep
     |
     +-- DownloadError --> failed, with text
     |
     +-- CancelledError -> paused
     |
     `-- anything else --> failed, "Something went wrong", type and place are logged
```

**Explanation.** Every path ends in a clear state. No download stays "running" without a task.

## 7. Retry

```
          +------------------------------------+
          v                                    |
  request --> ok? --yes--> new bytes: count = 0 --> next part
          | no
          v
  count = count + 1 --> 8 already? --yes--> give up
          | no
          v
  wait 1, 2, 4 ... 60 s (random 50-100%), at least "Retry-After"
          |
          `--> request
```

**Explanation.** Only failures *without new bytes* count.

## 8. From the source to the installer

```
  build.py
     |-- fetch_tools.py    yt-dlp, Deno, ffmpeg --> SHA-256 must fit
     |-- notices.py        licence texts
     |-- PyInstaller       app + host --> build/app/TezLoad
     |-- check             both programs start and test themselves
     |-- extension         only the needed files; a private key stops the build
     |-- Windows: Inno Setup --> dist/TezLoad-Setup.exe
     `-- Linux:   dpkg-deb   --> dist/tezload_VERSION_amd64.deb
```

**Explanation.** See [Build and packaging](../10-deployment-and-release/build-and-packaging.md).

## 9. The whole journey

```
  1 find a file on a website
        |
  2 click --> extension pauses the browser --> TezLoad says "accepted"
        |
  3 window: name, folder, size --> "Download now"
        |
  4 server: size, ETag --> 8 parts
        |
  5 bytes --> .tezpart --> each second: flush, positions
        |                         |
        |                   crash? --> restart --> paused --> resume
        |
  6 complete --> checksum? --> final name --> mark "from the internet"
        |
  7 message "Download finished" --> next download of the queue
```

**Explanation.** Each number has its own document: see the [index](../README.md).

---
Previous: [Sequence diagrams](sequence-diagrams.md) · [All documents](../README.md) · Next: [State machine diagrams](state-machines.md)
