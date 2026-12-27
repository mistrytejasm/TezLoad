# Tray, copied links and start with the PC

**Status:** Implemented. On plain GNOME the icon needs an extension; Ubuntu has it.

## Overview

Three small helpers that let TezLoad work in the background.

## For the user

| Helper | At first | Where |
|---|---|---|
| Icon next to the clock. X only hides the window | On | Settings > General |
| Message when a download finishes or fails | On | Settings > General |
| Offer links that I copy | Off | Settings > General |
| Start TezLoad with Windows (Ubuntu: when I sign in) | Off | Settings > General |

Copied links never start by themselves. Only one link to a known type, such as `zip` or `pdf`, is offered.

## Inside

```
  clipboard changed --> setting on? --> exactly one good link? --> known type?
                                                                      |
                              already offered, or copied by TezLoad? <-+
                                      | no
                                      v
                        bar above the list, and a notification

  close with X --> icon there and setting on? -- yes --> hide
                                              `- no ---> really exit

  several downloads end within 1.2 s --> one message for all
```

**Sequence:** Qt signal of the clipboard -> `MainWindow.clipboard_changed` -> `Tray.offer_link`.

**Data flow:** the text of the clipboard is only looked at in memory. It is not stored, logged or sent.

## Source

| Part | File | Name |
|---|---|---|
| Icon, messages | `tezload/ui/tray.py` | `Tray` |
| Copied links | `tezload/ui/main_window.py`, `tezload/ui/patterns.py` | `clipboard_changed`, `clipboard_link` |
| Startup | `tezload/core/startup.py` | `set_start_with_windows` |

## In the source

**In the source:** `MainWindow.closeEvent` in `tezload/ui/main_window.py`.

1. Is the user leaving TezLoad, or is the system shutting down? Then the window closes.
2. Is "keep running next to the clock" on? Then the window only hides.
3. Else TezLoad exits.

Step 1 is important: when Windows shuts down, the app must not say no. Otherwise the user would see "This app prevents the shutdown".

**Startup:** Windows gets one value under the registry key `Run` of the user, Ubuntu a file in `~/.config/autostart`. Both start TezLoad with `--minimized`, so no window appears.

## Dependencies

`QSystemTrayIcon` of Qt.

## Failures

| Situation | Reaction |
|---|---|
| No tray in the system | X closes TezLoad. The window can never disappear without a way back |
| The startup entry is lost after a new installation | It is written again at the next start |

**Missing:** nothing known, but the look on real Ubuntu desktops was NOT TESTED.

## Build it

**Common mistake:** hiding the window before checking that a tray icon exists.

**Tests:** `test_closing_hides_to_the_tray`, `test_windows_can_always_shut_down`, `test_clipboard_offers_only_when_wanted`, `test_messages_come_together`.

---
Previous: [Video tool updates](video-tool-updates.md) · [All documents](../README.md) · Next: [Languages and themes](languages-and-themes.md)
