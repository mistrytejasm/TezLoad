# TezLoad

A free download manager for Windows and Ubuntu, with an extension for Chrome and Brave.

![The main window of TezLoad with sample downloads](docs/images/main.png)

**Contents:**
[1 What it is](#1-what-tezload-is) ·
[2 What you need](#2-what-your-laptop-needs) ·
[3 Install](#3-install-tezload) ·
[4 Chrome](#4-add-the-extension-in-chrome) ·
[5 Brave](#5-add-the-extension-in-brave) ·
[6 Check the connection](#6-check-that-the-extension-is-connected) ·
[7 First download](#7-your-first-download) ·
[8 Pause and resume](#8-pause-resume-and-recovery-after-a-crash) ·
[9 Videos](#9-download-a-video-and-choose-the-quality) ·
[10 Audio](#10-audio-only) ·
[11 More tools](#11-queues-schedule-speed-limit-many-links-and-the-grabber) ·
[12 Settings](#12-all-settings) ·
[13 Updates](#13-update-tezload-and-the-video-tools) ·
[14 Uninstall](#14-uninstall) ·
[15 Problems](#15-common-problems) ·
[16 Developers](#16-for-developers) ·
[17 Limits](#17-known-limits-and-what-is-not-tested) ·
[18 Report a problem](#18-report-a-problem) ·
[19 Send a fix](#19-send-a-fix) ·
[20 Licence and legal](#20-licence-privacy-and-legal-use) ·
[21 Ubuntu](#21-ubuntu)

## 1. What TezLoad is

TezLoad downloads files, videos and music. It uses several connections for one file, and it can
continue a stopped download. It has no ads and no tracking, and it sends nothing about you to anyone.

**What it can do**
- Download one file with up to 32 connections. Pause it, and resume it later.
- Show each download in its own window, with its speed, time left and parts.
- Continue after a crash, a lost connection or a restart of the PC.
- Take over downloads from the browser.
- Download videos in the quality you choose, or only their sound.
- Sort files into folders, use queues, and start downloads at a set time.
- Limit the speed, add many links at once, and collect the files of a website.
- Check a file with its MD5 or SHA-256, and save your list to a file.
- English, Hindi and Gujarati. Light and dark look.

**What it does not do:** it does not break copy protection (DRM), paywalls or logins. Download only
what you are allowed to download.

**How it works**
```
  You click a download                You paste a link
  in Chrome or Brave                  into TezLoad
         |                                  |
         v                                  |
  TezLoad extension                         |
         |  (only inside your PC)           |
         v                                  v
  +------------------------ TezLoad ------------------------+
  |  asks you: name, folder, start now or later             |
  |                          |                              |
  |            +-------------+-------------+                |
  |            v                           v                |
  |     normal file                 video or sound          |
  |     several connections         picture + sound joined  |
  +------------+---------------------------+----------------+
               v                           v
        Downloads\TezLoad\Documents, Music, Video, ...
```

**New here?** Do these four things. It takes about five minutes.
1. [Install TezLoad](#3-install-tezload).
2. Add the extension in [Chrome](#4-add-the-extension-in-chrome) or [Brave](#5-add-the-extension-in-brave).
3. [Check that both are connected](#6-check-that-the-extension-is-connected).
4. [Download your first file](#7-your-first-download).

Something does not work? See [Common problems](#15-common-problems), or
[tell us](#18-report-a-problem).

**Ubuntu?** Follow [section 21](#21-ubuntu) to install it. The rest of this page is the same for both.

## 2. What your laptop needs

For Windows (for Ubuntu see [section 21](#21-ubuntu)):

- Windows 10 (version 1809 or newer) or Windows 11, 64-bit.
- About 400 MB of free space for TezLoad, and space for your downloads.
- Chrome or Brave, if you want to catch downloads from the browser.
- No admin rights. Python is not needed.

## 3. Install TezLoad

1. Open the [Releases page](https://github.com/mistrytejasm/TezLoad/releases), download `TezLoad-Setup.exe` from the
   version marked **Latest**, and double-click it. (The versions with `ubuntu` in their name are for Ubuntu.)
   You can also [build the installer yourself](#16-for-developers).
2. Windows may show a blue window: **"Windows protected your PC"**. This is SmartScreen. It appears
   because the installer has no paid signature. If you got the file from this project, click
   **More info**, then **Run anyway**. If you got it from somewhere else, do not run it.
3. Read the licence and accept it. Click **Next**, and then **Install**.
   *You should see* a progress bar. It takes about a minute.
4. Leave **Launch TezLoad** checked and click **Finish**.
   *You should see* the window "Welcome to TezLoad".
5. Follow the few short steps: language and look, download folder, and browser.
   *You should see* the empty main window at the end.

TezLoad is installed only for your Windows user, in `%LOCALAPPDATA%\Programs\TezLoad`.

## 4. Add the extension in Chrome

Browsers do not let a program add an extension by itself, so you do this once by hand.

1. In TezLoad, open **Tools > Connect a browser** and choose **Chrome**.
2. Press **Copy** next to `chrome://extensions`. Paste it into the address bar of Chrome and press Enter.
   *You should see* the page "Extensions".
3. Turn on **Developer mode** at the top right.
   *You should see* three new buttons.
4. Press **Load unpacked**. Choose the folder that TezLoad shows. After an installation it is
   `%LOCALAPPDATA%\Programs\TezLoad\extension`. (You can paste this into the folder window.)
   *You should see* a card with the name TezLoad.
5. Click the puzzle icon next to the address bar, and then the pin next to TezLoad.
   *You should see* the TezLoad button next to the address bar.

![The page Browser in the settings](docs/images/settings-browser.png)

## 5. Add the extension in Brave

1. In TezLoad, open **Tools > Connect a browser** and choose **Brave**.
2. Copy `brave://extensions` into the address bar of Brave and press Enter.
3. Turn on **Developer mode** at the top right.
4. Press **Load unpacked** and choose the same folder as for Chrome.
   *You should see* a card with the name TezLoad.
5. Click the puzzle icon and pin TezLoad.

You can use Chrome and Brave at the same time.

## 6. Check that the extension is connected

1. Start TezLoad.
2. Press the TezLoad button in the browser.
   *You should see* the green text **"Connected to TezLoad"**.
3. Look at the bottom of the TezLoad window.
   *You should see* **"Connected: Chrome"** (or Brave).

![The TezLoad button in the browser](docs/images/popup.png)

If it is not connected, see [Common problems](#15-common-problems).

## 7. Your first download

**From the browser**
1. Click a download on any web page.
   *You should see* the window "Download from the browser" with the name and size.
2. Change the name or folder if you want. Press **Download now**.
   *You should see* a window for this download, with its progress, speed, time left and parts.
3. You can pause or cancel there. Closing the window does not stop the download.
4. At the end, press **Open file** or **Show in folder** in the same window.

![The window of one download](docs/images/progress.png)

To see the window again, choose the download in the list and press **Ctrl+I**. If you do not want
these windows, turn them off in **Tools > Settings > Downloads**.

![A download from the browser](docs/images/from-browser.png)

**With a link**
1. Press **Add link** (Ctrl+N) and paste the link.
   *You should see* the size after a moment, and whether it can be paused.
2. Press **Download now**, or **Add to queue** for later.

Under **More options** you can choose the connections, give a login, and paste a **checksum** (MD5 or
SHA-256) from the website. TezLoad then checks the finished file, and a wrong file is not kept as
finished.

**Already there?** If the link is in your list or the file is in the folder, TezLoad asks: keep both, replace
the file, continue the old download, or skip.

**See the speed**

| Where | What it shows |
|---|---|
| **File speed**, in the list and the details | How fast this file is downloading |
| **TezLoad speed**, at the bottom | All downloads of TezLoad together |
| **Network speed** in the details, **Whole network** at the bottom | What the whole PC downloads now, with the browser and all other programs |

Internet providers sell their speed in Mbit/s, so the network speed is shown in both units:
12.5 MB/s is about 105 Mbit/s. If the network speed is much higher than the file speed, another
program is using your internet. This is not a speed test: it shows what is used now, not the
highest speed that you could get. TezLoad only reads the counters of the system and sends nothing.

To let the browser download a file itself, hold **Alt** while you click. If TezLoad is closed, the
browser always downloads the file itself.

## 8. Pause, resume, and recovery after a crash

1. Choose a download and press **Pause**. *You should see* the status "Paused".
2. Press **Resume**. *You should see* that it continues, and does not start from zero.

TezLoad saves its position every second. After a crash or a power cut, start TezLoad again and press
**Resume**. At most the last few seconds are downloaded again.

- Some servers cannot continue a download. The details then say **Can resume: No**.
- **"The link has expired"**: copy a new link from the website and press **Give a new link**. TezLoad
  first checks that it is the same file.
- **"The file changed"**: the server has another version now. TezLoad never mixes two versions, so
  you choose: restart from zero or remove.

**Clear the list:** choose downloads and press **Del**, or use **Downloads > Remove all**
(Ctrl+Shift+Del) for everything that the list shows. TezLoad asks first. Your files stay on the disk,
unless you check **Also delete the finished files from the disk**. Files deleted that way do not go
to the Recycle Bin.

## 9. Download a video and choose the quality

1. Open the page with the video and copy its address.
2. In TezLoad, press **Get video** (Ctrl+Shift+V), paste the address and press **Find video**.
   *You should see* a list of all qualities that the site really offers. This can take a minute.
3. Choose a line. "Video only" is fine: TezLoad adds the sound for you.
4. If you want, choose subtitles, the preview picture, or title and artist.
5. Press **Download now**.
   *You should see* "Downloading", then "Joining the parts", then "Finished".

![Choosing the quality of a video](docs/images/video.png)

In the browser, press the **Download** button that appears on a video. TezLoad looks for the qualities
as soon as the video has loaded, so the list is usually there when you click, and it stays there for the
next click. Pick a quality. *You should see* a TezLoad window with the quality, the size, the name and
the folder. The download starts when you press **Download now**.

![TezLoad asks before a video download](docs/images/confirm-video.png)

For a playlist, TezLoad shows a list with check boxes and one quality for all.

## 10. Audio only

1. Do steps 1 and 2 of section 9.
2. In the list, choose a line under **Audio only**.
3. At **Sound file**, choose the type:

| Choice | When to use it |
|---|---|
| Keep the original (best) | Best sound. The file is M4A or Opus |
| MP3 | For old players and cars |
| M4A | For phones |
| FLAC, WAV | For editing. Large files, but not better than the original |

4. Press **Download now**. *You should see* the finished file in the folder `Music` or the folder you chose.

Converting never improves the sound. It only changes the file type.

## 11. Queues, schedule, speed limit, many links and the grabber

**Queues and schedule** (Ctrl+U)
1. Press **New**, give a name, and choose how many downloads may run at once.
2. To start it by itself, check **Start this queue by itself**, and choose the time and days.
3. Choose what happens at the end: nothing, close TezLoad, sleep, or shut down. You always get 60
   seconds to cancel.
4. Press **Save**. To move a download, drag it onto the queue on the left side.

TezLoad must be running at the start time. It does not wake up a sleeping PC.

![Queues and schedule](docs/images/queues.png)

**Speed limit:** click **Limit** at the bottom right for everything. For one download, right-click it
and choose **Speed limit**.

**Many links** (Ctrl+B): paste links, one on each line. A pattern makes many links:
`https://example.com/file[01-20].zip` gives file01.zip to file20.zip. *You should see* the whole list
before anything is added.

**All links of a page:** right-click an empty place on the page in the browser, and choose **Download all links with TezLoad**. Or
select some text first to get only the links in it. Then check the files you want.

![All links of a page](docs/images/links.png)

**Website grabber** (Ctrl+G): it looks for files on a website.
1. Enter the start page and the file types, for example `pdf`.
2. Choose the link depth. 0 is only this page, 1 also follows its links.
3. Press **Search the site**. *You should see* the files appear. **Stop** ends the search.
4. Check the files you want and press **Add**.

It waits between requests and always follows the rules of the site (`robots.txt`). At the start it stays on
the same site and stops after 500 pages. You can change both.

**Categories:** TezLoad sorts files into Compressed, Documents, Music, Video and Programs by their type.
Change the types and folders, or add your own, with **Tools > Categories**.

**Change a download:** pause it, right-click it and choose **Edit download** for its name, folder, queue,
connections or checksum.

**Save the list:** **File > Export list** writes your list to a file, and **File > Import list** reads it on this
or another PC. Passwords and private downloads are not in it, but the links are, and a link can hold a secret
key. So do not give the file to strangers. Unfinished downloads begin again from zero after an import.

## 12. All settings

Open them with **Tools > Settings** (Ctrl+,).

| Page | Setting | What it does | At the start |
|---|---|---|---|
| General | Language | English, Hindi or Gujarati | English |
| General | Theme | Light, dark, or the same as Windows | Same as Windows |
| General | Start TezLoad with Windows | TezLoad starts hidden next to the clock | Off |
| General | Closing the window keeps TezLoad running next to the clock | X hides the window. Exit with a right-click on the icon | On |
| General | Show a message when a download finishes or fails | A Windows message | On |
| General | Offer links that I copy | Asks when you copy a link to a file. Nothing starts by itself | Off |
| Downloads | Download folder | Where files go. TezLoad makes folders such as Music in it | `Downloads\TezLoad` |
| Downloads | Connections for each file | 1 to 32. More is not always faster | 8 |
| Downloads | Speed limit for everything | 0 means no limit | No limit |
| Downloads | Show a progress window when I start a download | One window for each download that you start. Queues and long lists open none | On |
| Downloads | Scan finished files with Microsoft Defender | Shows the result. Never deletes a file | Off |
| Browser | Take over downloads from the browser | Off: the browser downloads everything itself | On |
| Browser | Ask me before each download from the browser | Off: they start at once | On |
| Browser | Repair browser connection | Tells the browsers again where TezLoad is | Button |
| Network | Proxy | Same as Windows, or your own | Same as Windows |
| Network | Proxy address, user name, password | Only for your own proxy | Empty |
| Saved logins | Site, user name, password | For sites that ask for a login. Kept in Windows Credential Manager | Empty |
| Video tools | Check for updates, Update, Go back | The programs that read videos | Buttons |

Right-click the TezLoad button in the browser and choose **Options** for the settings of the
extension: sites that always or never use TezLoad, file types, the smallest size, the button on
videos, looking for qualities before you click (on at the start), and your sign-in for videos (off at
the start).

On Ubuntu some names are different, for example "Start TezLoad when I sign in", and the Defender setting is
not there.

**Private windows:** the extension works there only after you allow it. See the
[user guide](docs/USER_GUIDE.md#private-windows).

## 13. Update TezLoad and the video tools

**TezLoad**
1. Run the new `TezLoad-Setup.exe`. You do not need to uninstall first. Your list and settings stay.
2. In the browser, open the extensions page and press the round arrow on the TezLoad card.

TezLoad does not look for its own updates.

**Video tools:** websites change often. When a video stops working, do this first.
1. Open **Tools > Settings > Video tools** and press **Check for updates**.
2. Press **Update** next to `yt-dlp`.
   *You should see* the new version number.
3. If the new version is worse, press **Go back**.

Updates come only from the official release pages, and TezLoad checks each file. Updates of `ffmpeg`
are blocked at the moment ([why](#17-known-limits-and-what-is-not-tested)).

## 14. Uninstall

1. Open Windows **Settings > Apps > Installed apps**, find **TezLoad**, and choose **Uninstall**.
2. You are asked if settings, download list and saved logins should be deleted too. **No** keeps them.
3. Remove the extension on the extensions page of the browser.

| What | Where | After uninstalling |
|---|---|---|
| Your downloaded files | The folders you chose | **Always stay** |
| Unfinished downloads (`.tezpart`) | The same folders | Stay. You can delete them |
| Settings, list, saved logins, logs | `%LOCALAPPDATA%\TezLoad` and Credential Manager | Stay, unless you answer Yes |
| The program | `%LOCALAPPDATA%\Programs\TezLoad` | Removed |
| The video tools, with their updates | `%LOCALAPPDATA%\TezLoad\tools` | Removed |

For Ubuntu see [section 21](#21-ubuntu).

## 15. Common problems

| Problem | What to do |
|---|---|
| The extension says that TezLoad is not running | Start TezLoad and press the button in the browser again |
| "TezLoad is not installed for this browser" | **Tools > Connect a browser > Repair browser connection**. Then close all windows of the browser and open it again |
| The browser still downloads by itself | Check that **Catch downloads** is on in the extension. Sites on your "never" list and downloads from a sent form stay in the browser |
| The extension is gone, or the browser warns about it | Turn on **Developer mode** on the extensions page again |
| A video is not found, or its download fails | Update `yt-dlp` (section 13) and try again |
| "This video is protected" | It has copy protection. TezLoad does not download it |
| A video needs your account | In the options of the extension, turn on **Use my sign-in for videos** |
| "The link has expired" | Copy a new link from the website and press **Give a new link** |
| The download is slow | Remove the speed limit. Try 4, 8 or 16 connections. Often the server is the limit |
| The server refuses the download | Use 1 or 2 connections. Some servers allow only one |
| It starts from zero after a pause | The server cannot continue downloads. The details show "Can resume: No" |
| The window is gone | Click the TezLoad icon next to the clock. It may be behind the small arrow |
| "TezLoad is already running, but it does not answer" | Wait a moment. If it stays, end TezLoad in the Task Manager and start it again |

## 16. For developers

| Folder | What is in it |
|---|---|
| `tezload/engine` | HTTP and FTP downloads, splitting, files |
| `tezload/core` | Manager, queues, schedule, settings, models, events |
| `tezload/media`, `tezload/grabber` | Videos (yt-dlp, Deno, ffmpeg) and the website grabber |
| `tezload/storage`, `tezload/ipc` | SQLite database, saved logins, and the connection to the browser |
| `tezload/ui` | All windows (PySide6) and the translations |
| `native_host` | The small program that the browser starts |
| `extension` | The extension for Chrome and Brave (Manifest V3) |
| `packaging` | Build of the app and the installer |
| `tests` | Tests. They use only local servers, except `-m live` |
| `docs` | [Design](docs/DESIGN.md), [decisions](docs/DECISIONS.md), [protocol](docs/PROTOCOL.md), [contracts](docs/CONTRACTS.md) |

**On Windows** you need Git Bash and [uv](https://docs.astral.sh/uv/), and Node.js for the extension tests.
The build gets Inno Setup by itself and unpacks it in `tools/inno`. For Ubuntu, see
[section 21](#21-ubuntu). Run these in the project folder:

```bash
# Prepare
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --group dev
.venv/Scripts/python.exe packaging/fetch_tools.py        # yt-dlp, Deno and ffmpeg, into build/tools
mkdir -p tools/bin && cp build/tools/* tools/bin/        # here the app and the tests look for them
export PLAYWRIGHT_BROWSERS_PATH="$PWD/tools/browsers"    # also needed in every new terminal for the tests
.venv/Scripts/python.exe -m playwright install chromium

# Run. TEZLOAD_HOME keeps the list and settings away from an installed TezLoad
export TEZLOAD_HOME="$PWD/build/home"
.venv/Scripts/python.exe -m tezload.app
.venv/Scripts/python.exe -m tezload.cli --help

# Test
.venv/Scripts/python.exe -m ruff check .
.venv/Scripts/python.exe -m pytest -q -rs
node --test tests/extension/*.mjs

# Build dist/TezLoad-Setup.exe
.venv/Scripts/python.exe packaging/build.py
```

The **command line** is only in the source, not in the installed app. It works without the window, but not at the same time as the window with the same data folder
(only `list` and `login` do):

| Command after `-m tezload.cli` | What it does |
|---|---|
| `add LINK` | Downloads a link. Options: `-o` folder, `-n` name, `-c` connections, `--checksum`, `--user`, `--limit 2M`, `--proxy` |
| `list` | Shows all downloads with their numbers |
| `resume 5`, `restart 5` | Continues number 5, or starts it from zero |
| `refresh 5 LINK` | Gives number 5 a new link |
| `remove 5` | Removes it from the list. With `--delete-file` also the file |
| `login SITE` | Saves a login. With `--forget` it is deleted |

These **environment variables** change where the programs look:

| Name | What it does |
|---|---|
| `TEZLOAD_HOME` | Another data folder: list, settings, logs, updated tools |
| `TEZLOAD_TOOLS` | A folder with yt-dlp, Deno, ffmpeg and ffprobe that is used first |
| `PLAYWRIGHT_BROWSERS_PATH` | Where the tests find Chromium. `tests/e2e` does not work without it |
| `TEZLOAD_APP` | `tests/e2e` then tests the app in this folder and not the source |

`packaging/build.py --app-only` stops before the installer. The finished files are in `build/app/TezLoad`.

A test that is shown as skipped did not run, so it is not a pass. A few tests measure speed and time. If one of
them fails on a busy PC, run it again alone. The tests in `tests/e2e` connect
Chromium to a test copy of TezLoad and remove that connection afterwards. On Windows they refuse to start when an
installed TezLoad is already connected to Chromium. Then remove that connection first, and press **Repair browser
connection** in TezLoad after the tests:

```bash
MSYS_NO_PATHCONV=1 reg delete 'HKCU\Software\Chromium\NativeMessagingHosts\com.tezload.host' /f
```

The extension keeps the same ID in every browser through a key in its manifest. The private key is not in this
repository.

## 17. Known limits, and what is not tested

All results are in the [test report](docs/TEST_REPORT.md). The checks that only a person can do are
in [manual tests](docs/MANUAL_TESTS.md).

**NOT TESTED yet**
- Real Chrome and real Brave. The extension was tested in Chromium, which both are built on.
- The right-click menu and private windows in a real browser.
- The icon next to the clock, Windows messages, and a real sleep or shutdown.
- Installing on a new Windows user account. Installing on one laptop worked.
- Uninstalling while TezLoad is running, and deleting the settings during it. A normal uninstall worked.
- Video qualities above 1080p. They are listed, but no such file was downloaded in a test.
- Losing the Wi-Fi and closing the lid on a real laptop.
- A real Ubuntu desktop. Ubuntu was tested in Docker, with a virtual screen.
- A long run of two hours. The last try was stopped after about 45 minutes.

**Known limits**
- The installer has no signature, so SmartScreen may warn.
- Updates of `ffmpeg` are blocked: its project moved to a new owner on GitHub, and a person must
  approve that first. The included version works.
- With several videos at the same time, the speed limit counts for each video.
- The installed app writes no log of its own errors, only a short log of the browser connection.
- After a power cut, a half-finished video can be damaged. Restart it. Normal files are safe.
- Unfinished private downloads are deleted when TezLoad closes.
- If you stop a Windows shutdown, TezLoad may already be closed. Everything is saved.
- TezLoad does not remember the window size and column widths.
- FTP does not work through a proxy, and HTTP Digest logins are not supported.
- Hindi and Gujarati texts have not been checked by a native speaker yet.

## 18. Report a problem

Did you find a mistake, or is something hard to understand? Please tell us. Every report helps.

1. Look at [Common problems](#15-common-problems) first. For videos, update `yt-dlp` (section 13).
2. Look at the [list of issues](https://github.com/mistrytejasm/TezLoad/issues). Maybe somebody has written about it already.
3. Press [New issue](https://github.com/mistrytejasm/TezLoad/issues/new/choose) and fill in the form:
   what you did, what you expected, and what happened. You need a free GitHub account.

Add the version of TezLoad (**Help > About**), your Windows or Ubuntu version, and your browser. A
screenshot helps a lot.

**Do not post** passwords, cookies, or private links. Issues can be read by other people. Hide such
things in screenshots too.

## 19. Send a fix

You can also repair something yourself. TejasH MistrY reviews every fix before it becomes part of TezLoad.

```
  fork on GitHub --> clone --> new branch --> change + test --> push --> pull request
                                                                             |
                                                                      review by TejasH
                                                                       |             |
                                                                   questions       merged
```

1. For anything bigger than a small fix, write an [issue](https://github.com/mistrytejasm/TezLoad/issues) first, so
   that nobody does the work twice.
2. Press **Fork** on GitHub. Then get your copy and make a branch:
   ```bash
   git clone https://github.com/YOUR-NAME/TezLoad.git
   cd TezLoad
   git switch -c fix-short-name
   ```
3. Prepare the project as in [section 16](#16-for-developers).
4. Change only what the fix needs, and add a test that fails without it.
5. Run the checks of section 16. All of them must pass.
6. Push the branch and open a **pull request** to the branch `dev`. Say what was wrong, why, and how
   you tested it.

Some rules: no way around copy protection, paywalls or logins; no tracking; and never write passwords,
cookies or full links to a log. Send only work that you wrote yourself.
Please read [CONTRIBUTING.md](CONTRIBUTING.md) first: it says which rights you give for your change.

## 20. Licence, privacy and legal use

**Licence.** Copyright (c) 2026 TejasH MistrY. TezLoad is under the
[PolyForm Noncommercial License 1.0.0](LICENSE). In short:

| | |
|---|---|
| Use it at home, for study or for a hobby | Yes, free |
| Read the code, change it, and share it for free with this licence and the author's name | Yes |
| Sell it, or use it in a business | No. Ask the author first |
| Warranty | None. You use it at your own risk |

The text in [LICENSE](LICENSE) is what counts. The source is open to read, but this is not an "open
source" licence, because it does not allow commercial use.

**Other programs.** TezLoad includes Qt, Python, yt-dlp, Deno, ffmpeg and others. They belong to their
authors and keep their own licences, and the rules above do not limit those. All texts and links to the
source code are in `THIRD_PARTY_NOTICES.txt` in the installation folder.

**Privacy.** TezLoad collects nothing about you. See [PRIVACY.md](PRIVACY.md).

**Use it legally.** You are responsible for what you download.
- Download your own files, free and openly licensed works, and what the owner or the law allows.
- Many websites, including big video sites, forbid downloading in their terms, even when the video is
  free to watch. Respect these terms.
- "Fair use" and similar rules are different in each country and depend on the case. They do not make
  every download legal.
- TezLoad does not break copy protection (DRM), paywalls or logins, and must not be used for that.

TezLoad is an independent project. It is not connected with Google, Chrome, Brave, Microsoft or any
website. Their names belong to their owners. This section is information, not legal advice.

## 21. Ubuntu

TezLoad runs on 64-bit Ubuntu 22.04 and newer (Intel and AMD, not ARM). The Ubuntu version is new, so
please [report](#18-report-a-problem) what does not work. It needs about 600 MB of free space.

**Install**
1. Open the [Releases page](https://github.com/mistrytejasm/TezLoad/releases) and download the file that ends in `_amd64.deb`. It is in
   the version with `ubuntu` in its name, marked **Pre-release**.
2. Open a terminal in the folder of the file and run:
   ```bash
   sudo apt install ./tezload_*_amd64.deb
   ```
   `apt` also installs the few system libraries that TezLoad needs.
3. Open **TezLoad** from the list of programs, or run `tezload`.
   *You should see* the window "Welcome to TezLoad".

**Connect Chrome or Brave**
1. Start the browser at least once before TezLoad, or press **Repair browser connection** in TezLoad.
2. Add the extension as in [section 4](#4-add-the-extension-in-chrome) or
   [section 5](#5-add-the-extension-in-brave). The folder is `/opt/tezload/extension`.

Use Chrome or Brave from their own websites (`.deb`). **Browsers from Snap or Flatpak cannot connect**,
because they are shut off from other programs. The Chromium of Ubuntu is a Snap.

**What is different from Windows**

| | Ubuntu |
|---|---|
| Program | `/opt/tezload` |
| Settings, list and logs | `~/.local/share/tezload` |
| Saved logins | The keyring of your desktop. Without one, logins cannot be saved |
| Updated video tools | `~/.local/share/tezload/tools` |
| Scan with Microsoft Defender | Not there |
| Opening a downloaded program or script | TezLoad always asks first |
| Icon next to the clock | Needs the AppIndicator extension. Ubuntu has it, plain GNOME does not |

**Update:** install the newer `.deb` file in the same way. TezLoad saves everything and closes first.

**Uninstall:** `sudo apt remove tezload`. Your downloads and settings stay. To delete the rest too:

| What | Where |
|---|---|
| Settings, list, logs, updated tools | The folder `~/.local/share/tezload` |
| Start at sign-in, if you had it on | `~/.config/autostart/tezload.desktop` |
| Connection to the browsers | `com.tezload.host.json` in the folder `NativeMessagingHosts` of each browser, for example in `~/.config/google-chrome` |
| Saved logins | Entries with `TezLoad:` in their name, in the program that manages your keyring |

**Build it yourself.** Everything runs in Docker, so nothing else is installed on your PC. The image needs about
3 GB. Run this in the project folder:
```bash
docker build -t tezload-ubuntu -f packaging/linux/Dockerfile .
docker run --rm --init -v "$PWD:/work" tezload-ubuntu python packaging/build.py
```
The result is `dist/tezload_VERSION_amd64.deb`. The tests also run in Docker, after the build:
```bash
docker run --rm --init --shm-size 512m -v "$PWD:/work" -e TEZLOAD_TOOLS=/work/build/tools tezload-ubuntu python -m pytest -q -rs
docker run --rm --init -v "$PWD:/work" tezload-ubuntu sh -c 'node --test tests/extension/*.mjs'
```

- In Git Bash on Windows, run `export MSYS_NO_PATHCONV=1` first. Without it, Docker gets a wrong folder and says
  that `packaging/build.py` does not exist.
- On Ubuntu, the new files belong to `root`. Take them back with `sudo chown -R "$USER" build dist tools`.
- Use another copy of the project than for the Windows build, because both write into `build`.
