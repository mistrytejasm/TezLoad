# User guide

The short version, with some extra tips. Longer explanations are in [Installation](01-getting-started/installation.md)
and [First run](01-getting-started/first-run.md).

## Install on Windows
1. Double-click `TezLoad-Setup.exe`. If Windows shows "Windows protected your PC", click **More
   info**, then **Run anyway**. This appears because the installer has no paid signature. Do it only
   with a file from this project.
2. Accept the licence. Click **Next**, **Install** and **Finish**.
3. Follow the steps in the window "Welcome to TezLoad".

## Install on Ubuntu
1. Download the file that ends in `_amd64.deb`, and open a terminal in its folder.
2. Run `sudo apt install ./tezload_*_amd64.deb`.
3. Open **TezLoad** from the list of programs.

What is different on Ubuntu: [Installation](01-getting-started/installation.md#ubuntu).

## Add the extension in Chrome or Brave
1. Open `chrome://extensions` or `brave://extensions`.
2. Turn on **Developer mode**.
3. Press **Load unpacked** and choose `%LOCALAPPDATA%\Programs\TezLoad\extension`, on Ubuntu
   `/opt/tezload/extension`.
4. Press the TezLoad button in the browser. It must say **"Connected to TezLoad"**.

## Private windows
1. Open the extensions page and press **Details** on the TezLoad card.
2. Turn on **Allow in Incognito** (Chrome) or **Allow in Private** (Brave).

TezLoad does not save these downloads in its list, and forgets them when it closes. The finished files
stay in your folder. An unfinished private download is deleted when TezLoad closes.

## Your first download

```
  click a download in the browser
        |
        v
  TezLoad asks: name and folder --> Download now
        |
        v
  progress window --> Pause / Resume whenever you want
        |
        v
  Open file, or Show in folder
```

## If something does not work

| Problem | What to do |
|---|---|
| The extension is not connected | Start TezLoad. Then **Tools > Connect a browser > Repair browser connection**, and restart the browser |
| The browser downloads by itself | Turn on **Catch downloads** in the extension. Is TezLoad running? |
| A video does not work | **Tools > Settings > Video tools > Check for updates**, then **Update** next to `yt-dlp` |
| The link has expired | Copy a new link from the website and press **Give a new link** |
| A download is slow | Remove the speed limit, and try 4, 8 or 16 connections |
| A question about a program file | TezLoad asks before it opens a program that has no internet mark, and on Ubuntu before every program. Open it only if you know where it comes from |
| No connection on Ubuntu | A browser from Snap or Flatpak cannot connect. Use the `.deb` from the website of the browser |

More problems and answers: [Troubleshooting](troubleshooting.md).

## Keyboard shortcuts

| Keys | Action | Keys | Action |
|---|---|---|---|
| Ctrl+N | Add link | Ctrl+R | Resume |
| Ctrl+Shift+V | Get video | Ctrl+P | Pause |
| Ctrl+B | Add many links | Space | Pause or resume |
| Ctrl+G | Website grabber | Ctrl+Shift+R | Restart |
| Ctrl+U | Queues and schedule | Del | Remove |
| Ctrl+O | Open file | Alt+Up, Alt+Down | Move in the queue |
| Ctrl+Shift+O | Show in folder | Ctrl+F | Search |
| Ctrl+I | Window of one download | Ctrl+Shift+Del | Remove all |
| Ctrl+Shift+L | Speed limit for everything | Ctrl+L | Give a new link |
| Ctrl+Alt+R | Resume all | Ctrl+Alt+P | Pause all |
| Ctrl+Shift+C | Copy link | Alt+Enter | Edit download |
| Ctrl+, | Settings | Ctrl+Q | Exit |
| Enter | Open a finished file, or pause and resume | F1 | All shortcuts |

## Your data
- TezLoad sends nothing about you to anyone. It only contacts the sites you download from, and the
  official release pages when you check for updates of the video tools.
- When a video has loaded in the browser, TezLoad asks that same site for its qualities, as a visitor who
  is not signed in. To stop this, turn off **Look for the qualities before I click** in the options
  of the extension. Private windows never do it.
- Settings and the list are in `%LOCALAPPDATA%\TezLoad`, on Ubuntu in `~/.local/share/tezload`. Passwords
  are in Windows Credential Manager, on Ubuntu in the keyring of your desktop.
- The list, and a list that you export, holds your links. Do not give it to strangers.
- Logs contain no links, cookies or passwords.
- More: [PRIVACY.md](../PRIVACY.md).
