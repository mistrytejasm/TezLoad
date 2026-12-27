# Checks by hand

These things need a real desktop, a real browser or a person. Each one stays `NOT TESTED` until you
have done it. Write `PASS` or `FAIL` in the last column. Nothing here deletes your own files.

Before you start: install TezLoad and add the extension (see the [user guide](USER_GUIDE.md)).

## Chrome and Brave
Do every check once in Chrome and once in Brave.

| No. | Do this | You should see | Chrome | Brave |
|---|---|---|---|---|
| 1 | Press the TezLoad button in the browser | "Connected to TezLoad" | NOT TESTED | NOT TESTED |
| 2 | Click a normal download on a web page | The "Download from the browser" window opens. After "Download now" the file arrives once | NOT TESTED | NOT TESTED |
| 3 | Exit TezLoad from the tray, then click a download | The browser downloads the file itself | NOT TESTED | NOT TESTED |
| 4 | Hold Alt and click a download | The browser downloads the file itself | NOT TESTED | NOT TESTED |
| 5 | Right-click a link, a picture, a video and a sound, and choose "Download ... with TezLoad" | Each one arrives in TezLoad | NOT TESTED | NOT TESTED |
| 6 | Right-click an empty place on a page, "Download all links with TezLoad" | A list of the links opens | NOT TESTED | NOT TESTED |
| 7 | Select some text with links, right-click, "Download selected links with TezLoad" | Only the links of the selected text are in the list | NOT TESTED | NOT TESTED |
| 8 | Open a page with a video and press the TezLoad button on the video | A list of qualities. The chosen one arrives with sound | NOT TESTED | NOT TESTED |
| 9 | Allow the extension in private windows, download a file there, then exit TezLoad and start it again | The download is no longer in the list. The file itself is still there | NOT TESTED | NOT TESTED |
| 10 | Download a file from a site where you are signed in | The real file arrives, not a sign-in page | NOT TESTED | NOT TESTED |
| 11 | Watch the screen while the browser talks to TezLoad | No black window flashes | NOT TESTED | NOT TESTED |

## The app on a real desktop

| No. | Do this | You should see | Result |
|---|---|---|---|
| 12 | Close the window with X | TezLoad stays next to the clock. A click on its icon opens it again | NOT TESTED |
| 13 | Let a download finish while the window is hidden | A Windows message "Download finished" | NOT TESTED |
| 14 | Start TezLoad a second time | The window that is already open comes to the front | NOT TESTED |
| 15 | Turn on "Start TezLoad with Windows", then restart the PC | TezLoad is next to the clock | NOT TESTED |
| 16 | Drag a download to another place in a queue with the mouse | The order changes | NOT TESTED |
| 17 | Set a queue to "Put the PC to sleep" with a small download | A 60 second countdown, then sleep. After waking up everything works | NOT TESTED |
| 18 | Turn off the Wi-Fi during a download for one minute | The download waits and continues | NOT TESTED |
| 19 | Close the lid (sleep) during a download, then open it | The download continues or can be resumed | NOT TESTED |
| 20 | Set the Windows display scale to 125% and 150% | All texts and buttons are complete | NOT TESTED |
| 21 | Use Hindi and Gujarati | The texts sound natural | NOT TESTED |
| 22 | Use Windows Narrator (Ctrl+Windows+Enter) in the main window | It reads the buttons and the downloads | NOT TESTED |

## The order of the checks

```
  install --> connect the browser --> first download --> video
                                                           |
  uninstall <-- update <-- tray, sleep, shutdown <---------+

  each check:  do it --> compare with "You should see" --> PASS or FAIL
```

## Installer

| No. | Do this | You should see | Result |
|---|---|---|---|
| 23 | Install on a new Windows user account | TezLoad starts, and videos work | NOT TESTED |
| 24 | Install a second time over the first one | Settings and list are still there | NOT TESTED |
| 25 | Uninstall and answer "No" to the question about settings | The program is gone. Your downloaded files are still there | NOT TESTED |
| 26 | Install again, then uninstall while TezLoad runs, and answer "Yes" | TezLoad closes by itself. Settings, list and saved logins are gone. Your downloaded files are still there | NOT TESTED |

## Ubuntu
On a real Ubuntu desktop, with Chrome or Brave from their own websites (`.deb`).

| No. | Do this | You should see | Result |
|---|---|---|---|
| 27 | Install the `.deb` and open TezLoad from the list of programs | The welcome window | NOT TESTED |
| 28 | Add the extension, then do checks 1 to 11 | The same results | NOT TESTED |
| 29 | Close the window with X | The icon is in the top bar, and a click opens the window again | NOT TESTED |
| 30 | Save a login in the settings, then restart TezLoad and use it | The keyring keeps it | NOT TESTED |
| 31 | Turn on "Start TezLoad when I sign in", then sign out and in | TezLoad runs | NOT TESTED |
| 32 | Set a queue to "Put the PC to sleep" with a small download | A 60 second countdown, then sleep | NOT TESTED |
| 33 | Do these checks once with Wayland and once with X11 (choose it at the sign-in) | No difference | NOT TESTED |
