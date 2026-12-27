# Installation

## Windows

You need Windows 10 (version 1809 or newer) or Windows 11, 64-bit, and about 400 MB of free space. You need no
admin rights and no Python.

1. Open the [release v0.1.0](https://github.com/mistrytejasm/TezLoad/releases/tag/v0.1.0) and download
   `TezLoad-Setup.exe`.
2. Double-click it. Windows may show **"Windows protected your PC"**. This is SmartScreen: it warns about every
   program without a paid signature. If you got the file from this project, click **More info**, then **Run anyway**.
3. Accept the licence, then **Next**, **Install**, **Finish**.
4. Follow the window "Welcome to TezLoad": language, download folder, browser.

The program goes to `%LOCALAPPDATA%\Programs\TezLoad`, your list and settings to `%LOCALAPPDATA%\TezLoad`.

**Check the file** (optional). Run this in PowerShell and compare the result with the SHA-256 on the release page:

```powershell
Get-FileHash TezLoad-Setup.exe
```

## Ubuntu

You need 64-bit Ubuntu 22.04 or newer on an Intel or AMD processor. This version is a beta: it was tested in Docker,
not on a real desktop.

1. Open the [release v0.1.0-ubuntu](https://github.com/mistrytejasm/TezLoad/releases/tag/v0.1.0-ubuntu) and download
   the file that ends in `_amd64.deb`.
2. In the folder of the file, run:

```bash
sudo apt install ./tezload_*_amd64.deb
```

3. Open **TezLoad** from the list of programs, or run `tezload`.

| | Windows | Ubuntu |
|---|---|---|
| Program | `%LOCALAPPDATA%\Programs\TezLoad` | `/opt/tezload` |
| List, settings, log of the host | `%LOCALAPPDATA%\TezLoad` | `~/.local/share/tezload` |
| Saved logins | Windows Credential Manager | The keyring of your desktop |
| Icon next to the clock | Always | Needs the AppIndicator extension; Ubuntu has it, plain GNOME does not |

## Connect Chrome or Brave

A program cannot silently add an extension, so you do it once by hand.

```
  Tools > Connect a browser        shows the address and the folder
            |
            v
  chrome://extensions  (Brave: brave://extensions)
            |
            v
  switch on "Developer mode"  -->  "Load unpacked"  -->  choose the folder "extension"
            |
            v
  press the TezLoad button in the browser: "Connected to TezLoad"
```

The folder is `%LOCALAPPDATA%\Programs\TezLoad\extension` on Windows and `/opt/tezload/extension` on Ubuntu.
Edge and Chromium also get the connection; only Chromium was tested.

**Ubuntu:** use Chrome or Brave from their own websites (`.deb`). Browsers from Snap or Flatpak are shut off from other
programs and cannot connect. The Chromium of Ubuntu is a Snap. Start the browser once before TezLoad, or press
**Repair browser connection**, because the browser first has to create its settings folder.

## Update

- **Windows:** run the new installer. It closes TezLoad, and your list and settings stay.
- **Ubuntu:** install the newer `.deb` in the same way.
- **Extension:** press the round arrow on its card on the extensions page.
- **Video tools:** see [Video tool updates](../04-feature-guides/video-tool-updates.md).

TezLoad does not look for new versions of itself.

## Uninstall

- **Windows:** Settings > Apps > Installed apps > TezLoad. You are asked if the settings, the list and the saved logins
  should go too. "No" keeps them.
- **Ubuntu:** `sudo apt remove tezload`. The rest stays; see the table below.
- Remove the extension on the extensions page of the browser.

Your downloaded files always stay.

### What stays on Ubuntu

| What | Where to delete it |
|---|---|
| Settings, list, logs, updated video tools | The folder `~/.local/share/tezload` |
| Start at sign-in, if you had it on | `~/.config/autostart/tezload.desktop` |
| Connection to the browsers | `com.tezload.host.json` in the folder `NativeMessagingHosts` of each browser, for example in `~/.config/google-chrome` |
| Saved logins | Entries with `TezLoad:` in their name, in the program that manages your keyring |

---
Previous: [Project overview](project-overview.md) · [All documents](../README.md) · Next: [First run](first-run.md)
