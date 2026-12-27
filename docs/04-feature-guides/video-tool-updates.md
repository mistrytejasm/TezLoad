# Video tool updates

**Status:** Implemented for yt-dlp and Deno. ffmpeg: the update is blocked on purpose.

## Overview

Video sites change often, and an old yt-dlp stops working. You can update the tools without a new TezLoad, and go back if the new version is worse.

## For the user

Settings > **Video tools** > **Check for updates**, then **Update**. **Go back** uses the version before.

**Why does ffmpeg not update?** The project that builds it has moved to a new owner on GitHub. TezLoad accepts releases only from the owner that a person has checked, so it refuses. The installed ffmpeg keeps working.

## Inside

```
  GitHub: latest release of the approved project
        |
        v
  download into a NEW folder  tools/yt-dlp-3fa9...
        |
        v
  SHA-256 equal to the published one? -- no --> delete the new folder
        | yes
        v
  start it: does it tell its version? -- no --> delete the new folder
        | yes
        v
  write active.json: current = new, previous = old        <-- the only moment of change
        |
        v
  delete versions older than that
```

**Sequence:** window -> `Engine.update_tool` -> events `ToolProgress` -> new version in the window.

**Data flow:** release page (JSON) -> `Release` -> file -> folder -> `active.json` -> `find_tools()` at the next video.

## Source

| Part | File | Name |
|---|---|---|
| Update | `tezload/media/updater.py` | `update`, `latest_release` |
| Which version | `tezload/media/tools.py` | `find_tools`, `read_state`, `write_state` |
| Window | `tezload/ui/settings_dialog.py` | - |

## In the source

**In the source:** `_switch` in `tezload/media/updater.py`.

A small file says which version is in use, and which one was used before. Only this file is replaced.

This is an **atomic** change: something that happens completely or not at all. The old program is never overwritten, so a running download is not disturbed, and a power cut leaves the old version working.

**In the source:** `_expected` in `tezload/media/updater.py`.

It returns the SHA-256 that the release page has published. If there is none, nothing is installed.

If the checksum is published in two places, both must agree.

## Dependencies

The pages of GitHub. TezLoad contacts them only when you press the buttons.

## Failures

| Situation | Reaction |
|---|---|
| Wrong checksum, damaged archive | Nothing is installed |
| The new version does not start | The old one is kept |
| The project has a new owner | Refused |
| Both folders are lost | The supplied version is used |

**Weakness:** file and checksum come from the same place. Whoever takes over that project's account can change both. A signature check would be stronger.

## Build it

New folder, check, try, switch one small file. Never replace a program in place. **Common mistake:** unpacking an archive with the paths inside it; a name like `../../x` would leave the folder.

**Tests:** 15 tests in `tests/integration/test_updater.py` with a local server.

---
Previous: [Virus scan and safe opening](virus-scan-and-safe-opening.md) · [All documents](../README.md) · Next: [Tray, copied links and start with the PC](tray-clipboard-and-startup.md)
