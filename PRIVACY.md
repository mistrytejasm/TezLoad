# Privacy

TezLoad has no server, no account, no ads and no tracking. The author receives nothing about you.

## What stays on your PC

| Data | Where |
|---|---|
| Your list of downloads, with their links | `%LOCALAPPDATA%\TezLoad`, on Ubuntu `~/.local/share/tezload` |
| Settings | The same folder |
| A log of the browser connection: time, type of message and result. No links, cookies or passwords | The same folder |
| Saved logins, also for a proxy | Windows Credential Manager, on Ubuntu the keyring of your desktop |
| A list that you export, with its links | The file that you chose |
| Settings of the extension | Your browser |

Downloads from a private window are not saved in the list. The Windows uninstaller asks if it
should delete the list, settings, log and logins. On Ubuntu you delete them yourself:
[What stays on Ubuntu](docs/01-getting-started/installation.md#what-stays-on-ubuntu). The settings of the extension go away when you remove it from the
browser. An exported list stays until you delete it.

## What the extension reads, and why

| Permission | Why |
|---|---|
| Downloads | To take over a download that you start |
| Read websites | To find the links and videos of a page, and to show the button on videos |
| Web requests | To notice videos that a page plays. It does not change or block anything |
| Cookies | Some files need your login. The cookies for the site of a file go to the TezLoad app on your PC when a download is taken over. For videos this is off until you turn it on |
| Native messaging | To talk to the TezLoad app on the same PC |
| Context menus, storage, scripting, alarms | The right-click menu, your settings, and keeping both of these working |

The extension sends this only to the TezLoad app on your PC. The app sends a cookie only to the site
that it belongs to. Cookies stay in memory. For a video they are also in a private file while its
qualities are looked up and while it downloads. That file is deleted right after, and after a crash at the
next start.

## What goes to the internet

- Requests to the sites that you download from, or that you search with the website grabber. They see your
  IP address, as in a browser. For downloads from the browser they also get its name and version, as usual,
  and the site that you came from.
- When you open a page with a video, TezLoad may ask that site for the qualities before you click. You
  can turn this off in the options of the extension. It never happens in private windows.
- Requests to GitHub, only when you press **Check for updates** or **Update** for the video tools.

Data is never sold, and never used for ads.

## Questions

Write an [issue](https://github.com/mistrytejasm/TezLoad/issues). Issues are public, so do not post private data.
