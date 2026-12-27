# Step-by-step guide

The whole documentation on one page, in 27 small steps and in simple English. Every idea has a drawing, and every step ends with one sentence to remember. Read it from top to bottom, or choose a part.

| Part | Steps | What it is about |
|---|---|---|
| [The basics](#the-basics) | 1 to 3 | How a download works, and what a download manager adds. |
| [The parts of the program](#the-parts-of-the-program) | 4 to 6 | Who does what, and why the work is divided. |
| [The heart: loading a file in parts](#the-heart-loading-a-file-in-parts) | 7 to 9 | From a link to a finished file. This is the most important part of the guide. |
| [Never lose or damage a file](#never-lose-or-damage-a-file) | 10 to 13 | What happens when the line breaks, the PC crashes or the file changes. |
| [Many downloads at once](#many-downloads-at-once) | 14 to 17 | States, queues, limits and the memory of the program. |
| [Clicks, videos and sound](#clicks-videos-and-sound) | 18 to 19 | The two features with the most moving parts. |
| [Security and tests](#security-and-tests) | 20 to 21 | How the program protects you, and how we know that it works. |
| [Make your own](#make-your-own) | 22 to 24 | From the source to an installer, and how to write your own small version. |
| [Features, problems and words](#features-problems-and-words) | 25 to 27 | Come back to this part whenever you need it. |

## The basics

How a download works, and what a download manager adds.

### Step 1: What happens in a normal download

When you click a file, your browser asks another computer, the **server**, to send it. The file travels as **bytes**: small pieces of data, one after the other. The browser writes them to your disk until the last one has arrived.

```
 YOU             BROWSER                SERVER
  |  click          |                      |
  |---------------->|  "send me film.zip"  |
  |                 |--------------------->|
  |                 |<== byte 1, 2, 3 =====|
  |                 |<== ... ==============|
  |                 |<== last byte ========|
  |   film.zip      |                      |
  |<----------------|                      |
```

This has three weak points:

1. **One connection.** Many servers give each connection only a part of their speed.
2. **A break is expensive.** If the line breaks at 90%, you often start again from zero.
3. **No order.** Twenty files start at once and slow each other down.

> **Remember:** A download is bytes going from a server to your disk. Everything else on this page makes that faster or safer.

### Step 2: What TezLoad does differently

Think of moving house. One person carrying 100 boxes needs all day. Eight people carrying boxes at the same time are faster, if the door is wide enough. TezLoad does this with bytes: it cuts the file into parts and loads several parts at once.

```
 Browser:   server ===========================> file

 TezLoad:   server === part 1 ===>  +-------+
                   === part 2 ===>  | one   |
                   === part 3 ===>  | file  |
                   === part 4 ===>  +-------+
                                        |
                                        v
                            position saved every second
```

| Problem | Answer of TezLoad |
|---|---|
| Server limits each connection | Up to 32 connections for one file |
| PC crashes at 90% | Continues from the saved position |
| Link expires | Give a new link, keep the progress |
| 200 files to load | Queue and schedule |
| Video without a download button | Shows the real qualities, joins picture and sound |

Is it always faster? **No.** If your own internet line is the limit, more connections do not help. We measured it with a server on the same PC that gives each connection 2 MB/s:

```
  1 connection   |##                              1.9 MB/s
  4 connections  |########                        7.9 MB/s
  8 connections  |################               15.6 MB/s
 16 connections  |#############################  29.2 MB/s
```

Without that limit, all of them reached about the same speed (173 to 188 MB/s).

> **Remember:** More connections help only when the server limits each one.

### Step 3: Install it and load your first file

1. Get the installer from the Releases page of the project: `TezLoad-Setup.exe` for Windows 10 or 11, or the `.deb` file for Ubuntu 22.04 or newer.
2. Windows may warn you, because the installer has no paid signature. Continue only if the file comes from the project page.
3. In TezLoad, open **Tools > Connect a browser** and follow the steps. You turn on "Developer mode" in Chrome or Brave and load the folder that TezLoad shows.
4. Press the TezLoad button in the browser. It must say "Connected to TezLoad".
5. Click any download on a web page.

```
 click a download in the browser
       |
       v
 TezLoad asks: name? folder? ---> Download now
       |
       v
 progress window: speed, time left, parts
       |                    |
       |                    +--> Pause ... Resume
       v
 Open file, or Show in folder
```

To leave one file to the browser, hold **Alt** while you click. With a link in your hand, press **Ctrl+N** in TezLoad and paste it.

> **Remember:** If TezLoad is closed, your browser simply downloads as before.

**More detail:** [Project overview](project-overview.md), [Installation](installation.md), [First run](first-run.md).

## The parts of the program

Who does what, and why the work is divided.

### Step 4: The four players

TezLoad is not one block. Four programs work together, and each has one job.

```
 BROWSER            HELPER            TEZLOAD
 +-----------+     +---------+     +-------------------+
 | extension |---->| tezload |---->| window            |
 | sees your |     | -host   |     |   |    ^          |
 | click     |<----| carries |<----|   v    |          |
 +-----------+     | messages|     | engine            |---> internet
                   +---------+     |   |      |        |
                                   |   v      v        |
                                   | list   tools      |
                                   +-------------------+
                                            |
                                            v
                                     yt-dlp, ffmpeg
                                     (only for videos)
```

- The **extension** lives in the browser and notices your click.
- The **helper** (`tezload-host`) carries messages. A browser does not let an extension talk to programs directly. It allows only this way.
- The **app** has the window and the engine.
- The **tools** know video sites. They are separate programs, so if one crashes, TezLoad goes on.

Everything runs on your PC. There is no TezLoad server and no account.

> **Remember:** Extension sees, helper carries, app works.

### Step 5: Two workers inside the app

Imagine a restaurant with one person who takes orders **and** cooks. While they cook, nobody answers the guests. So a restaurant has a waiter and a cook. TezLoad has the same idea: two **threads**, which are two lines of work in one program.

```
 WINDOW THREAD (waiter)          ENGINE THREAD (cook)
 ----------------------          --------------------
 you click "Pause"
    |
    |---- call: pause number 5 ------->|
    |                                  | stops the download
    | window stays quick,              | saves the position
    | you can click on                 |
    |                                  |
    |<--- event: number 5 is paused ---|
    v
 the row shows "Paused"
```

1. The window **asks** with a *call*: "please pause number 5".
2. It does not wait. You can go on clicking.
3. The engine does the work.
4. The engine **tells** with an *event*: "number 5 is paused".
5. The window shows it.

The engine sends only **copies** of its data. So the window can never disturb it.

> **Remember:** Calls go down, events come up, nobody waits for the other.

### Step 6: Floors of a building

The program is built like a house. Each floor may use only the floors below it.

```
 +----------------------------------------------+
 | ui          windows, tray, languages         |
 +----------------------------------------------+
 | core        list, queues, schedule, settings |
 +-----------+-----------+---------+------------+
 | engine    | media     | grabber | storage    |
 | HTTP, FTP | videos    | links of| database,  |
 | files     |           | a site  | passwords  |
 +-----------+-----------+---------+------------+
```

Why so strict? The engine does not know that a window exists. So you can test it without a window, use it from the command line, or replace the window one day without touching the downloads.

What is it built with?

| Part | Technology | Why |
|---|---|---|
| App | Python 3.12 | Easy to read, good network libraries |
| Window | PySide6 (Qt) | Same code for Windows and Ubuntu |
| HTTP | httpx | Many connections, exact control |
| List | SQLite | A safe database in one file |
| Videos | yt-dlp, Deno, ffmpeg | Know the sites, join the streams |
| Extension | JavaScript, Manifest V3 | The only kind Chrome accepts |

> **Remember:** Lower floors never know about the floors above.

**More detail:** [System overview](../02-architecture/system-overview.md), [Technology stack](../02-architecture/technology-stack.md).

## The heart: loading a file in parts

From a link to a finished file. This is the most important part of the guide.

### Step 7: Check the link and ask for one byte

A link can be nonsense or even dangerous, so it is checked first. Only `http`, `https`, `ftp` and `ftps` are allowed.

Then TezLoad needs to know three things: How large is the file? Can I load it in parts? Which version is it? It finds out with a trick: it asks for **only the first byte**.

```
 TEZLOAD                               SERVER
    |  "only byte 0, please"              |
    |------------------------------------>|
    |                                     |
    |  206  OK, here is a part            |  parts work
    |  bytes 0-0 of 104857600             |  size: 100 MB
    |  ETag "5f3c-a81"                    |  this version
    |<------------------------------------|
```

The server's answer has a number, the *status*:

```
 answer
   |
   +-- 206  part sent -------> several connections, can pause
   +-- 200  whole file ------> one connection, no real resume
   +-- 404, 403 -------------> stop, tell the user
   +-- 429, 503  "busy" -----> wait, then try again
```

The **ETag** is like a fingerprint. If the file changes on the server, its ETag normally changes too. We need it later for "Resume".

> **Remember:** One small question tells us size, version, and whether parts work.

### Step 8: Cut the file into parts

Now the file is divided. With 4 connections and 100 MB, each gets 25 MB. A part has three numbers: where it **starts**, where it **ends**, and its **position**, the next byte to load.

```
 0 MB        25 MB       50 MB       75 MB      100 MB
 |=====>.....|===>.......|=======>...|==>........|
  part 1      part 2      part 3      part 4
  ^    ^     ^
  |    |     end
  |    position (moves to the right)
  start
```

All parts go into **one** file at the right place. So nothing has to be joined at the end, and no extra space is needed. Until it is finished, the file is called `NAME.tezpart`.

A part is never smaller than 1 MB. A file of 3 MB gets at most 3 parts, because opening a connection for a tiny piece costs more than it saves.

> **Remember:** Start, end, position. With these three numbers a part can always continue.

### Step 9: A fast connection helps a slow one

Connections are not equally fast. If connection 1 finishes early, it should not sleep while connection 3 still has much to do. So it takes **half of the largest rest**.

```
 before:  part 3  |==>..................................|
                                  36 MB left

 after:   part 3  |==>................|
          part 5                      |>................|
                      18 MB left           18 MB left
                      old connection       free connection
```

1. A connection has finished its part.
2. It looks for the part with the most missing bytes.
3. It cuts the rest in the middle.
4. It takes the second half. The old connection stops at the new end.
5. If less than 2 MB are left, cutting is not worth it, and the connection ends.

> **Remember:** Nobody is idle while there is still work.

**More detail:** [URL processing](../03-core-components/url-processing.md), [Download engine](../03-core-components/download-engine.md).

## Never lose or damage a file

What happens when the line breaks, the PC crashes or the file changes.

### Step 10: Save the position in the right order

The bytes are in the file. The positions are in a database. Both must fit together, also if the power fails **right now**. So the order is important.

```
 RIGHT                          WRONG
 1. bytes really on the disk    1. save position "50 MB"
 2. save position "50 MB"       2. bytes really on the disk
         |                              |
    power cut between              power cut between
         |                              |
         v                              v
 database: 49 MB                database: 50 MB
 file:     50 MB                file:     49 MB
 loads 1 MB again: fine         1 MB is missing: DAMAGED
```

"Really on the disk" needs an extra step. The system likes to keep new data in memory for a while. **Flush** means: write it to the disk now. TezLoad does this once a second, then saves the position.

> **Remember:** The database may know too little, never too much.

### Step 11: Pause and resume

Pausing is easy: stop loading and save. Resuming is the hard part, because hours can lie between. The file on the server may be another one now.

```
 Resume
   |
   v
 part file still there? ----- no ----> start from zero
   | yes
   v
 ask the server: size? ETag? date?
   |
   v
 the same as before? -------- no ----> STOP and ask you
   | yes
   v
 each part continues at its position
```

Why ask you and not simply go on? Half of the old version and half of the new one would make a broken file. TezLoad **never mixes two versions**.

Has the link expired? Copy a new one from the website and press **Give a new link**. TezLoad checks that it leads to the same file and keeps your progress.

> **Remember:** Continue only if it is certainly the same file.

### Step 12: When something goes wrong

Errors are divided into kinds. This makes the reaction easy.

```
 error
   |
   +-- the line broke, server busy ----> wait and try again
   |
   +-- not found, not allowed ---------> stop with a clear text
   |
   +-- file has changed ---------------> ask you
   |
   +-- disk full, drive missing -------> stop, keep the progress
```

Between two tries it waits longer each time: about 1 second, then 2, 4, 8, up to 60. A busy server is not helped by a thousand quick questions.

```
 try 1  x
 wait   -
 try 2     x
 wait      --
 try 3          x
 wait           ----
 try 4                    ok --> go on
```

After 8 failures in a row without any new byte it gives up. If only one of 8 connections breaks, the other 7 go on.

> **Remember:** Try again when it can help. Otherwise say clearly what is wrong.

### Step 13: A safe name and a safe finish

The name of a file comes from the server, so it can be a trap. A name like `../../Startup/virus.exe` tries to leave your download folder. TezLoad cleans every name.

```
 "../../start.bat"  --> only the last piece --> start.bat
 "a:b?.zip"         --> forbidden signs     --> a_b_.zip
 "CON.txt"          --> reserved by Windows --> _CON.txt
 "" (empty)         --> a default           --> download
```

Then come the last steps:

```
 all parts full
   |
   v
 right size? --> checksum right? --> NAME.tezpart
                 (if you gave one)       |
                                         v
                              name free? --no--> NAME (1)
                                 | yes
                                 v
                              final name
```

A **checksum** is a short number calculated from the whole file. If the website shows one, you can enter it, and TezLoad compares.

> **Remember:** Never trust a name from outside, and never overwrite a file by accident.

**More detail:** [Pause and resume](../03-core-components/pause-resume.md), [Reliability and recovery](../05-system-design/reliability-and-recovery.md), [File management](../03-core-components/file-management.md).

## Many downloads at once

States, queues, limits and the memory of the program.

### Step 14: The life of a download

Every download is in exactly one **state**. Only certain steps are allowed. This is called a *state machine*.

```
            +---------+
   add ---->| queued  |<-----------------------+
            +----+----+                        |
                 v                             |
            +---------+                        |
            | probing |  asks size and name    |
            +----+----+                        |
                 v                             |
            +-------------+                    |
            | downloading |---+                |
            +----+--------+   |                |
                 |            v   videos only  |
                 |       +---------+           |
                 |       | merging |           |
                 v       +----+----+           |
            +-----------+     |                |
            | completed |<----+                |
            +-----------+                      |
                                               |
 stopped or broken on the way:                 |
 +--------+   +--------+                       |
 | paused |   | failed |-------- Resume -------+
 +--------+   +--------+
```

Why so strict? With loose yes/no marks, a download could be "finished" and "running" at the same time. With one state and fixed steps, that is impossible.

> **Remember:** One download, one state, only allowed steps.

### Step 15: Queues and the clock

Twenty downloads at once share one line, and all are slow. A **queue** lets only a few run. The normal limit is 3.

```
 waiting in line               running (3 places)
 [7] [6] [5] ----------------> [4] [3] [2]      [1] finished
          ^                              |
          |     a place is free:         |
          +---- take the next one -------+
```

A queue can start by the clock, for example at night:

```
 18:00        22:00                    06:00        08:00
   |------------|========================|------------|
                ^ start                  ^ stop
                  downloads run            paused, go on
                                           next night
```

At the end, the queue can close TezLoad or put the PC to sleep or shut it down. You always get 60 seconds to cancel. If the PC sleeps at 22:00, TezLoad notices the missed start after waking up. It cannot wake the PC itself.

> **Remember:** Few at a time, in order, at the hour you choose.

### Step 16: Speed limit and folders

A speed limit works like a bucket of coins. Each second, new coins fall in. Each byte costs one coin. When the bucket is empty, the download waits.

```
   coins fall in: 2 MB each second
        |
        v
   +----------+
   |  o o o   |---> pay for the next bytes ---> download goes on
   +----------+
     empty? ------> wait for new coins
```

Finished files are sorted by their type:

```
 report.pdf ---> Documents
 song.mp3 -----> Music
 film.mp4 -----> Video
 data.zip -----> Compressed
 setup.exe ----> Programs
 other --------> the download folder itself
```

You can also paste many links at once (**Ctrl+B**). A pattern such as `file[01-20].zip` stands for 20 links. The **website grabber** (**Ctrl+G**) searches a website for files and respects its rules for programs (`robots.txt`).

> **Remember:** The bucket keeps the speed, the ending chooses the folder.

### Step 17: The memory of TezLoad

When you close TezLoad, it must not forget. The list is stored in a **database**: tables in one file called `tezload.db`.

```
 categories              queues
 +-----------+           +-----------+
 | Music     |           | Main      |
 +-----+-----+           +-----+-----+
       | has many              | has many
       v                       v
 +-----------------------------------+
 | downloads                         |
 | link, name, folder, size, state   |
 +----------------+------------------+
                  | has many
                  v
 +-----------------------------------+
 | segments (the parts)              |
 | start, end, position              |
 +-----------------------------------+

 settings: a table of its own
```

| What | Where it is kept |
|---|---|
| List, positions, settings | `tezload.db` |
| Saved passwords | The password store of your system |
| Cookies | Only in memory, and for a video in a private file while it loads |
| Downloads from private windows | Only in memory |

A database is better than a simple text file, because a change happens completely or not at all, also in a power cut.

> **Remember:** Your list survives a restart. Your secrets are never written into it.

**More detail:** [Download manager](../03-core-components/download-manager.md), [Queues and scheduler](../03-core-components/queues-and-scheduler.md), [Persistence](../03-core-components/persistence.md).

## Clicks, videos and sound

The two features with the most moving parts.

### Step 18: How a click reaches TezLoad

There is one golden rule: **you must never lose a download.** So the extension does not cancel the browser's download. It only pauses it and asks.

```
 you click a file
      |
      v
 extension pauses the browser's download
      |
      v
 "TezLoad, do you want it?" --> helper --> app
      |
      +-- clear "yes" ------> browser forgets it,
      |                       TezLoad loads it
      |
      +-- "no", an error,
          or silence -------> browser goes on
```

How long does each one wait?

```
 extension  |=========================|  5.0 s
 helper     |====================|       4.0 s
 app        |=================|          3.5 s, then refuses
```

The times get shorter on purpose. If the app is too slow, it refuses late messages, and the browser has already gone on. So a file is never loaded twice.

Downloads from a sent form, such as an order, are never taken over. Asking twice could order twice.

> **Remember:** Without a clear "yes", the browser keeps the file.

### Step 19: How a video is downloaded

A video site often has no single file. Picture and sound are apart, each cut into many small pieces. Two free programs help: **yt-dlp** knows the sites, and **ffmpeg** joins picture and sound.

```
 address of the page
      |
      v
 yt-dlp: which qualities are there?
      |
      v
 you choose, for example 1080p
      |
      v
 picture  [1][2][3][4][5]...  --+
                                +--> ffmpeg joins --> film.mp4
 sound    [1][2][3][4][5]...  --+
      |
      v
 check: picture? sound? right height? --> finished
```

1. Press **Get video** (Ctrl+Shift+V) or the button on the video.
2. Choose a quality. TezLoad shows only what the site really offers.
3. Or choose **Audio only** and a type such as MP3. Converting never improves the sound, it only changes the file type.
4. At the end TezLoad checks the file. If the site promised 1080p and sent less, you see an error and not a false "finished".

Copy-protected videos (DRM) are refused on purpose. Many sites also forbid downloading in their terms. **You are responsible for what you download.**

> **Remember:** yt-dlp finds, ffmpeg joins, TezLoad checks.

**More detail:** [Browser integration](../03-core-components/browser-integration.md), [Video download](../03-core-components/video-download.md).

## Security and tests

How the program protects you, and how we know that it works.

### Step 20: Everything from outside is a stranger

A program that talks to the internet must expect tricks. TezLoad treats all input as untrusted.

```
 websites -----+
 file servers -+--> [ check ] --> TezLoad --> your disk
 extension ----+        |
 other lists --+        +--> bad? refuse
```

| Trick | Protection |
|---|---|
| A name that leaves the folder | Only the last piece of the name counts |
| A link that contains a command | Links are never given to a command line |
| Text that changes the database | Values are always kept apart from commands |
| A false server | Certificates are always checked |
| A redirect that steals cookies | A cookie goes only to its own site |
| A changed video tool | Its SHA-256 checksum must fit |

TezLoad sends nothing about you to anyone, and full links are not written to logs, because a link can hold a secret key.

> **Remember:** Check first, use later.

### Step 21: How it is tested

Tests are small programs that try the big one. They are ordered like a pyramid: many small quick ones, few large slow ones.

```
             /\
            /  \      whole way: real browser, app, file
           /----\
          /      \    parts together: engine + test server,
         /        \   real windows without a screen
        /----------\
       /            \ one function: very fast,
      /--------------\ thousands of random inputs
```

The best idea is a **test server that behaves badly on purpose**. It breaks connections, becomes slow, changes the file or says "busy". Afterwards the test asks one simple question:

```
 file on the server  ==  file on the disk ?
        every single byte must be the same
```

On 27 December 2026 all automatic tests passed: 684 on Windows (1 skipped) and 688 on Ubuntu in Docker (6 skipped), plus 84 for the extension on each. **Not tested yet:** real Chrome and Brave (Chromium was used), a real Ubuntu desktop, and videos above 1080p.

> **Remember:** Not "does it say finished?", but "are the bytes right?"

**More detail:** [Security](../05-system-design/security.md), [Testing strategy](../08-testing/testing-strategy.md).

## Make your own

From the source to an installer, and how to write your own small version.

### Step 22: From source to installer

Your friends have no Python. **Packaging** puts Python, the libraries, the tools and the app together.

```
 source code
     |
     v
 1 get yt-dlp, Deno, ffmpeg --> checksum right?
     |
     v
 2 PyInstaller: app + Python in one folder
     |
     v
 3 start it once: does every part load?
     |
     +--> Windows: Inno Setup --> TezLoad-Setup.exe
     |
     +--> Ubuntu:  dpkg-deb ----> tezload_0.1.0_amd64.deb
```

Step 3 is important: a missing part is found here and not by a user.

New work goes a fixed way:

```
 own branch --> pull request --> dev --> main --> release
                    |
                    v
             tests and review
```

> **Remember:** Pack everything, start it once, then publish.

### Step 23: Build your own in twelve steps

The best way to understand it is to build a small one. The full tutorial is [Build from scratch](../09-build-from-scratch/README.md). This is the way:

```
 PLAN                 ENGINE               PROGRAM
 1 requirements       5 check links        9  window
 2 drawing            6 load in parts      10 join both threads
 3 empty project      7 list and queue     11 tests
 4 data and log       8 database           12 package
      |                    ^  |                 ^
      +--------------------+  +-----------------+
```

| Step | You can do this afterwards |
|---|---|
| 1 to 4 | Explain your plan, and open an empty window |
| 5 to 6 | Load a real file in 4 parts |
| 7 to 8 | Pause, resume, and restart without losing the list |
| 9 to 10 | Click instead of typing |
| 11 to 12 | Prove that it works, and give it to a friend |

Three mistakes almost everybody makes:

1. Loading the file on the window's thread. The window freezes.
2. Saving the position before the bytes are on the disk. The file gets a hole.
3. Trying again after every error, also after "not found".

> **Remember:** Build the engine first. The window is the easy part.

### Step 24: What is still missing

An honest list belongs to every project.

```
 now (0.1.0)          next                  later
 +-------------+     +----------------+    +-----------------+
 | Windows     |     | log file       |    | signed installer|
 | Ubuntu beta |---->| automatic tests|--->| extension store |
 | 3 languages |     | on GitHub      |    | update notice   |
 +-------------+     +----------------+    +-----------------+

 "next" and "later" are ideas, not promises
```

- There is no version for macOS, Android or iPhone, and no extension for Firefox.
- The installer has no signature, so Windows warns.
- The app writes no log of its own errors, which makes problems hard to find.
- With several videos at once, the speed limit counts for each one.
- Around 9 January 2027 the fixed ffmpeg download disappears. After that, the installer cannot be built from a fresh copy until somebody enters a newer one. Installed programs are not affected.

> **Remember:** Knowing the limits is part of understanding a program.

**More detail:** [Build and packaging](../10-deployment-and-release/build-and-packaging.md), [Known limitations](../11-improvements/known-limitations.md).

## Features, problems and words

Come back to this part whenever you need it.

### Step 25: All features on one map

TezLoad has 23 features with a guide of their own. They fall into six groups.

```
                         TEZLOAD
                            |
   +---------+---------+----+----+---------+---------+
   |         |         |         |         |         |
  ADD      LOAD      VIDEO    ORGANISE   CONTROL   PROTECT
  link     parts     quality  queues     progress  checksum
  many     resume    sound    schedule   window    virus scan
  browser  FTP       button   categories limit     private
  grabber  new link  updates  finish     tray      logins
```

| You want to | Open or press |
|---|---|
| Add one link | **Add link**, Ctrl+N |
| Add many links or a pattern | Ctrl+B |
| Get a video or only its sound | **Get video**, Ctrl+Shift+V |
| Search a website for files | Ctrl+G |
| Pause, resume | Ctrl+P, Ctrl+R |
| See the window of one download | Ctrl+I |
| Queues and schedule | Ctrl+U |
| All settings | Ctrl+, |
| Remove everything from the list | Ctrl+Shift+Del. Your files stay unless you tick the box |

> **Remember:** Learn Ctrl+N, Ctrl+P and Ctrl+R first. The rest can wait.

### Step 26: When something does not work

Find out first **where** the problem is. One small test divides it in half: paste the link directly into TezLoad.

```
 Does the link work when you paste it (Ctrl+N)?
    |
    +-- yes --> the browser connection is the problem
    |             |
    |             v
    |           Tools > Connect a browser >
    |           Repair browser connection,
    |           then restart the browser
    |
    +-- no
         |
         +-- a video? ---> Settings > Video tools:
         |                 update yt-dlp
         |
         +-- "The link has expired"
         |        `------> Give a new link
         |
         +-- slow or refused?
                  `------> try 1 or 2 connections
```

| You see | It means | Do this |
|---|---|---|
| "The file changed" | The server has a new version | Restart it from zero |
| It starts from zero after a pause | The server cannot send parts | Nothing to repair, do not pause it |
| "This video is protected" | Copy protection | TezLoad does not load it |
| Browser from Snap or Flatpak on Ubuntu | It is shut off from other programs | Use the `.deb` from the browser's website |

Still stuck? Write an issue on the project page: what you did, what you expected, what happened. Never post passwords, cookies or private links.

> **Remember:** Divide the problem in half, then in half again.

### Step 27: The most important words

Here they are in the order in which you meet them.

```
 URL --> probe --> parts --> .tezpart --> finished file
           |         |           |
          ETag     range       flush
```

| Word | In simple English |
|---|---|
| Byte | One small piece of data. A MB is about a million of them |
| Server | A computer that sends you something |
| URL | The address of a file, the link |
| HTTP | The language between browser and server. HTTPS is the encrypted form |
| Range | "Send me only these bytes" |
| ETag | The fingerprint of one version of a file |
| Part, segment | A piece of the file with its own connection |
| Flush | Write to the real disk now |
| Thread | A line of work inside a program |
| Event | A message: "this has happened" |
| Queue | A line of downloads that wait |
| State | What a download is doing now |
| Database | Tables in a file that survive a power cut |
| Extension | A small program inside the browser |
| Checksum | A short number that proves two files are the same |
| Packaging | Making one installer out of all parts |

> **Remember:** If you can explain these words to a friend, you have understood the program.

**More detail:** [Troubleshooting](../troubleshooting.md), [FAQ](../faq.md), [Glossary](../glossary.md).

---
[All documents](../README.md) · Next: [Project overview](project-overview.md)
