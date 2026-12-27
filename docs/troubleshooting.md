# Troubleshooting

## Where is the problem?

```
  Does the link download when you paste it into TezLoad (Ctrl+N)?
     |
     +-- yes --> the connection to the browser ----> "Browser"
     |
     +-- no
          |
          +-- it is a video ----------------------> "Videos"
          +-- it is a normal file ----------------> "Downloads"
          `-- TezLoad does not open at all -------> "The app"
```

## Browser

| Problem | What to do |
|---|---|
| The extension says that TezLoad is not running | Start TezLoad and press the button in the browser again |
| "TezLoad is not installed for this browser" | **Tools > Connect a browser > Repair browser connection**. Then close all windows of the browser and open it again |
| The browser still downloads by itself | Is **Catch downloads** on in the extension? Sites on your "never" list and downloads from a sent form stay in the browser |
| The extension is gone, or the browser warns | Turn on **Developer mode** on the extensions page again |
| Ubuntu: it never connects | A browser from Snap or Flatpak cannot connect. Use Chrome or Brave from their own websites |
| No button on a video | Is it switched off for this site? Look at the options of the extension |

## Downloads

| Problem | What to do |
|---|---|
| "The link has expired" | Copy a new link from the website and press **Give a new link** |
| "The file changed" | The server has another version. Restart it, or keep what you have |
| It starts from zero after a pause | The server cannot continue. The details show "Can resume: No" |
| Slow | Remove the speed limit. Try 4, 8 or 16 connections. Often the server is the limit |
| The server refuses | Use 1 or 2 connections |
| "The disk is full" | Make space, then **Resume** |
| "The drive of this download is not connected" | Connect the drive, then **Resume** |
| Checksum is wrong | **Restart**. If it is wrong again, the file on the server is another one |

## Videos

| Problem | What to do |
|---|---|
| Not found, or the download fails | Update `yt-dlp`: **Settings > Video tools > Check for updates** |
| "This video is protected" | It has copy protection. TezLoad does not download it |
| It needs your account | In the options of the extension, turn on **Use my sign-in for videos** |
| Damaged after a power cut | **Restart** the download |

## The app

| Problem | What to do |
|---|---|
| The window is gone | Click the TezLoad icon next to the clock. It may be behind the small arrow |
| "TezLoad is already running, but it does not answer" | Wait a moment. If it stays, end TezLoad in the Task Manager and start it again |
| Ubuntu: a password cannot be saved | The keyring of your desktop is locked or missing |
| It does not start, and names the download list | Copy the data folder first. Then rename `tezload.db`: TezLoad starts with an empty list |

## Developers

| Problem | What to do |
|---|---|
| "The video tool yt-dlp is missing" | Copy `build/tools` to `tools/bin`: [setup](01-getting-started/development-setup.md) |
| Browser tests do not find Chromium | Set `PLAYWRIGHT_BROWSERS_PATH` in this terminal |
| `tests/e2e` refuses to start | An installed TezLoad is connected to Chromium: [Running tests](08-testing/running-tests.md) |
| Docker does not find `packaging/build.py` | `export MSYS_NO_PATHCONV=1` in Git Bash |
| A test of speed fails | Run it again alone |

More: [Debugging](08-testing/debugging.md).

## Report a problem

1. Look at the [open issues](https://github.com/mistrytejasm/TezLoad/issues).
2. Press [New issue](https://github.com/mistrytejasm/TezLoad/issues/new/choose): what you did, what you expected, what happened, your system and browser, and the version.
3. **Do not post** passwords, cookies or private links, also not in screenshots.

---
Previous: [FAQ](faq.md) · [All documents](README.md)
