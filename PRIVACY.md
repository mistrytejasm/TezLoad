# Privacy

TezLoad has no server, no account, no ads and no tracking. The author receives nothing about you.

## What stays on your PC

| Data | Where |
|---|---|
| Your list of downloads, with their links | `%LOCALAPPDATA%\TezLoad`, on Ubuntu `~/.local/share/tezload` |
| Settings | The same folder |
| Logs, without links, cookies or passwords | The same folder |
| Saved logins | Windows Credential Manager, on Ubuntu the keyring of your desktop |
| Settings of the extension | Your browser |

Downloads from a private window are not saved in the list. The Windows uninstaller can delete all of
this. On Ubuntu, delete the folder.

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
that it belongs to. Cookies stay in memory. For a video they are also in a private file while the
download runs.

## What goes to the internet

- Requests to the sites that you download from. They see your IP address, as in a browser.
- When you open a page with a video, TezLoad may ask that site for the qualities before you click. You
  can turn this off in the options of the extension. It never happens in private windows.
- Requests to GitHub, only when you press **Check for updates** or **Update** for the video tools.

Data is never sold, and never used for ads.

## Questions

Write an [issue](https://github.com/mistrytejasm/TezLoad/issues). Issues are public, so do not post private data.
