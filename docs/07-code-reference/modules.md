# Modules

Every module of TezLoad with its public classes and functions. This page was made from the source, with the descriptions that stand there. Names that begin with `_` are inner
helpers and are left out. The most important functions are explained in [Functions](functions.md).

**How to read it:** "Methods" lists what other parts may call.


## Which folder may use which

```
  tezload/ui            windows
      |
      v
  tezload/core          manager, queues, settings, events
      |
      +---------> tezload/engine      HTTP, FTP, files
      +---------> tezload/media       videos
      +---------> tezload/grabber     links of a website
      +---------> tezload/storage     database, logins
      `---------> tezload/ipc         rules for browser messages
                       ^
                       |
  native_host ---------+              the helper of the browser
```

## The app: start and folders

### `tezload/app.py`

Starts the desktop app.

| Name | Description |
|---|---|
| `main()` |  |

### `tezload/branding.py`

The app's name in one place, so it can be changed easily.

### `tezload/cli.py`

A small command line for the engine. Try: python -m tezload.cli add &lt;link>

| Name | Description |
|---|---|
| `parse_size(text)` | 500K, 2M and 1.5G are per second; 0 means no limit. |
| `show_size(count)` |  |
| `show_event(event)` |  |
| `arguments()` |  |
| `show_list()` |  |
| `change_login(args)` |  |
| async `run_download(args)` |  |
| `main(argv)` |  |

### `tezload/config.py`

Folders used by the app. TEZLOAD_HOME moves them, which keeps tests away from real data.

| Name | Description |
|---|---|
| `data_dir()` |  |
| `settings_home()` | Linux only: where all programs keep their settings, such as ~/.config. |
| `program(name)` | The file name of a program on this system. |
| `outside_env()` | The environment for other programs. On Linux the packaged app has its own library folder, and other programs must not load their libraries from there. |
| `database_path()` |  |
| `log_dir()` |  |
| `tools_dir()` |  |
| `default_download_dir()` |  |
| `is_packaged()` | True inside the installed app, False when running from source. |
| `install_dir()` | The folder of the program, or the project folder when running from source. |
| `extension_dir()` |  |
| `icon_path()` | Packaged as data next to the code, so it is found in both cases. |


## `tezload/core`

### `tezload/core/api.py`

What the UI may ask the engine to do. `core/service.py` implements it.

| Name | Description |
|---|---|
| class `Snapshot` |  |
| class `Api` | Methods: `snapshot`, `check_link`, `check_duplicate`, `add`, `add_many`, `confirm`, `pause`, `resume`, `restart`, `remove`, `refresh_link`, `pause_all`, `resume_all`, `set_speed_limit`, `edit`, `save_category`, `delete_category`, `save_queue`, `delete_queue`, `start_queue`, `stop_queue`, `move`, `cancel_finish`, `save_settings`, `save_login`, `export_list`, `import_list`, `probe_media`, `add_media`, `tool_status`, `update_tool`, `roll_back_tool`, `start_grab`, `stop_grab`, `browser_state`, `register_browsers` |

### `tezload/core/browser.py`

Answers messages from the browser extension. They were already checked by ipc/protocol.py.

| Name | Description |
|---|---|
| class `BrowserRequests` | Methods: `handle`, `close` |
| `format_message(f)` |  |

### `tezload/core/categories.py`

Sorts downloads into categories by file extension, then by MIME type.

| Name | Description |
|---|---|
| `clean_extensions(values)` |  |
| `find_category(categories, file_name, mime)` |  |
| `folder_of(category, download_dir)` | A category folder may be a full path or a name inside the download folder. |

### `tezload/core/engine.py`

The whole engine behind one object. Implements core/api.py. Lives on the engine thread.

| Name | Description |
|---|---|
| class `Engine` | Methods: `emit`, `run_clock`, `close`, `snapshot`, `describe`, `check_link`, `check_duplicate`, `add`, `add_many`, `confirm`, `pause`, `resume`, `restart`, `remove`, `refresh_link`, `pause_all`, `resume_all`, `set_speed_limit`, `edit`, `cancel_finish`, `save_category`, `delete_category`, `save_queue`, `delete_queue`, `start_queue`, `stop_queue`, `move`, `save_settings`, `save_login`, `export_list`, `import_list`, `probe_media`, `add_media`, `tool_status`, `update_tool`, `roll_back_tool`, `start_grab`, `stop_grab`, `browser_state`, `register_browsers` |

### `tezload/core/events.py`

Typed messages between the UI and the engine. Frozen, so threads can share them safely.

| Name | Description |
|---|---|
| class `DownloadAdded` |  |
| class `DownloadRemoved` |  |
| class `StatusChanged` |  |
| class `ProgressChanged` |  |
| class `FileChangedOnServer` | The user must choose: restart from zero, or cancel. |
| class `ResumeUnavailable` |  |
| class `DownloadChanged` | Name, folder, category, queue or order changed. `download` is a copy. |
| class `ConfirmDownload` | The browser sent this download. It waits until the UI calls confirm() or remove(). |
| class `LinkChecked` | The late answer of a slow server, for a download that still waits for the user. |
| class `BrowserDownloadStarted` | It started at once, because the user does not want to be asked first. |
| class `ChooseLinks` | The browser sent many links. The UI shows the list; nothing is added yet. |
| class `QueueStateChanged` |  |
| class `ListsChanged` | Categories, queues or settings changed. Ask for a new snapshot. |
| class `FinishCountdown` | seconds counts down from 60. 0 means it happens now, None means it was cancelled. |
| class `ExitRequested` |  |
| class `BrowserConnected` |  |
| class `ShowWindow` | A second copy of the app was started. |
| class `ScanFinished` |  |
| class `GrabFound` |  |
| class `GrabProgress` |  |
| class `GrabFinished` |  |
| class `ToolProgress` |  |
| class `NetworkSpeed` | Bytes per second that the whole PC receives now, all programs together. |
| class `AddDownload` |  |
| class `PauseDownload` |  |
| class `ResumeDownload` |  |
| class `RestartDownload` |  |
| class `RemoveDownload` |  |
| class `RefreshLink` |  |
| class `SetSpeedLimit` |  |

### `tezload/core/instance.py`

Only one engine may use the data folder at a time, or two could write the same file.

| Name | Description |
|---|---|
| class `AlreadyRunning` |  |
| class `InstanceLock` | Windows releases the lock by itself when the process ends, even after a crash. |

### `tezload/core/limiter.py`

Speed limit: a token bucket. Tokens are bytes, and they refill at the chosen speed.

| Name | Description |
|---|---|
| class `TokenBucket` | Methods: `rate`, `set_rate`, `take` |

### `tezload/core/manager.py`

Owns all downloads. Lives on the engine's event loop and tells the UI what happens.

| Name | Description |
|---|---|
| `kind_of(url)` |  |
| `checked_url(url)` |  |
| class `DownloadManager` | Methods: `handle`, `add`, `last_order`, `is_running`, `start`, `requeue`, `env_for`, `changed`, `hands_off`, `can_start`, `pause`, `resume`, `restart`, `remove`, `refresh_link`, `set_speed_limit`, `wait`, `close` |

### `tezload/core/models.py`

Shared data types. The values match the CHECK rules in the database.

| Name | Description |
|---|---|
| class `Kind` |  |
| class `Status` |  |
| `can_change(old, new)` |  |
| class `ErrorCode` |  |
| class `SegmentState` |  |
| class `Credentials` | Never saved in the database. repr hides the password so it cannot reach a log. |
| class `RequestContext` | Secrets for one request. Kept in memory only, and hidden from repr. |
| class `Download` | Methods: `private` |
| class `Category` |  |
| class `AfterAction` |  |
| class `Schedule` |  |
| class `Queue` |  |
| class `Settings` | Everything the user can change. Unknown saved names are ignored. Methods: `from_dict`, `to_dict` |
| class `LinkInfo` | What a check of a link found, for the "Add download" dialog. |
| class `OnDuplicate` |  |
| class `DuplicateInfo` |  |
| class `MediaFormat` |  |
| class `Subtitle` |  |
| class `PlaylistEntry` |  |
| class `MediaInfo` |  |
| class `MediaOptions` | Saved in Download.media_options as a dict. Methods: `from_dict`, `to_dict` |
| class `ToolStatus` |  |
| class `GrabOptions` |  |

### `tezload/core/network.py`

How fast this PC is downloading right now, all programs together.

| Name | Description |
|---|---|
| `received()` | Bytes received by each real adapter that is connected. None: the system does not say. |
| class `NetworkMeter` | Bytes per second over the same few seconds as the speed of a download. Methods: `update` |

### `tezload/core/power.py`

Sleep and shut down. Only called after the countdown, and always replaced in tests.

| Name | Description |
|---|---|
| `run(action)` |  |

### `tezload/core/queues.py`

Runs queues: starts waiting downloads in order, up to each queue's limit.

| Name | Description |
|---|---|
| class `QueueRunner` | Methods: `waiting`, `active`, `start`, `stop`, `fill`, `job_ended` |

### `tezload/core/scan.py`

Optional virus scan of a finished file with Microsoft Defender.

| Name | Description |
|---|---|
| `find_scanner()` |  |
| async `scan(path, scanner)` | (True, ...) clean, (False, ...) threat found, (None, ...) could not scan. |

### `tezload/core/scheduler.py`

Start and stop times of queues. All times are local. Pure functions plus one small class.

| Name | Description |
|---|---|
| `check_schedule(plan)` | Raises ValueError with a readable text. |
| `windows(plan, first, last)` | Every (start, stop or None) whose start is on a day from first to last. |
| `is_open(plan, now)` | True inside a start-stop window. A schedule without a stop time has no window. |
| `last_action(plan, after, until)` | The newest "start" or "stop" with after &lt; time &lt;= until. Covers a PC that was asleep. |
| class `Scheduler` | Methods: `due` |

### `tezload/core/service.py`

Runs the engine on its own thread. The UI talks only to this class.

| Name | Description |
|---|---|
| class `EngineService` | Methods: `start`, `stop`, `call`, `browser_request` |

### `tezload/core/startup.py`

Start with the PC. Windows: one value under the current user's Run key. Linux: one small file in the autostart folder of the user.

| Name | Description |
|---|---|
| `command()` |  |
| `set_start_with_windows(on, key)` |  |

### `tezload/core/transfer_list.py`

Export and import of the download list as JSON. Cookies and passwords are never included.

| Name | Description |
|---|---|
| `write_list(path, items, categories, queues)` |  |
| `read_list(path)` | (download, category name, queue name) for each row. Raises ValueError with a clear text. The file may come from another person, so nothing in it is trusted. |


## `tezload/engine`

### `tezload/engine/config.py`

Engine settings that do not belong to one download.

| Name | Description |
|---|---|
| class `EngineConfig` |  |

### `tezload/engine/errors.py`

Errors used by the engine. Their texts are shown to the user, so they never contain URLs.

| Name | Description |
|---|---|
| class `DownloadError` | The download has to stop. |
| class `FileChanged` | The server has a different file now. Old and new bytes must never be joined. |
| class `LinkRefused` | The server answered 401, 403, 404 or 410 (or the FTP equivalent). |
| class `Temporary` | Worth trying again after a wait. |

### `tezload/engine/files.py`

Safe file names and the unfinished ".tezpart" file.

| Name | Description |
|---|---|
| `split_name(name)` |  |
| `clean_name(name, longest)` | Turn any text from a server or web page into one harmless file name. |
| `drive_ready(folder)` | False when the drive or network share is not connected. (Linux: a missing disk only shows as a missing folder.) |
| `reserve(folder, name, overwrite)` | Create an empty part file whose final name is also free. Never touches existing files. With `overwrite` the final name may exist: it is replaced only when the download is complete. |
| `private_name()` | For unfinished files of private windows: says nothing about the content, and can be found again after a crash. |
| `reserve_private(folder)` |  |
| `private_parts(folders)` |  |
| `delete_private(path)` |  |
| `copy_safely(old, new)` | The copy is really on the disk when this returns. |
| `move_to_final(part, folder, name, overwrite)` | Rename. Never replaces another file unless `overwrite` was chosen by the user. Blocks; call it from a helper thread. |
| `mark_from_internet(path)` | Windows then warns before opening the file. Disks without this feature are fine too. |
| `disk_error(err)` |  |
| `parse_checksum(text)` | Accepts "sha256:&lt;hex>", "md5:&lt;hex>" or only the hex digits. |
| `file_hash(path, kind, stop)` |  |
| class `PartFile` | The unfinished file. `sync` may run in a helper thread while writes continue. Methods: `size`, `set_size`, `write_at`, `sync`, `close` |

### `tezload/engine/ftp_task.py`

One FTP or FTPS download. ftplib blocks, so it runs in its own thread.

| Name | Description |
|---|---|
| class `FtpProbe` |  |
| class `FtpConnection` | Methods: `open`, `read`, `stop`, `close` |
| async `probe_ftp(url, context, env)` |  |
| `check_same_ftp_file(item, found)` |  |
| class `FtpTransfer` | Methods: `run` |

### `tezload/engine/http_task.py`

One HTTP download: probe, several connections, retries and resume.

| Name | Description |
|---|---|
| class `Probe` |  |
| `read_range(reply)` | (first byte, last byte, total) of a 206 answer, or None if it is unusable. |
| async `probe_once(session, url)` | Ask for one byte. This is more reliable than HEAD, which many servers handle badly. |
| async `probe(session, url, config)` |  |
| `same_validators(item, etag, modified)` | Compare what we saved with what the server says now. If nothing can be compared although we saved something, the safe answer is "not the same". |
| `check_same_file(item, found)` |  |
| async `probe_link(url, context, env)` | Used to check a new link before it replaces an expired one. |
| class `HttpTransfer` | Methods: `run` |
| `same_validators_if_sent(item, etag, modified)` | Like same_validators, but a 206 answer may leave the validators out. |

### `tezload/engine/net.py`

HTTP requests: redirects, cookies, logins, proxy, and clear errors.

| Name | Description |
|---|---|
| `origin(url)` | scheme://host:port, with the port always written out. |
| `split_login(url)` | Take "user:password@" out of a URL, so it is never saved or shown. |
| `tls_context()` | Always verifies. Trusts the usual public list plus the Windows certificate store. |
| class `HttpSession` | All requests of one download. Every open request has its own connection (HTTP/1.1). Methods: `get` |
| `check_status(reply)` |  |
| `parse_retry_after(value)` | The header holds either seconds or a date. |
| `name_from(url, disposition, mime)` | The server's suggested name, or the last part of the link. Not cleaned yet. |

### `tezload/engine/retry.py`

Growing waits with some randomness, so many connections do not all retry at once.

| Name | Description |
|---|---|
| class `Backoff` | Methods: `reset`, `exhausted`, `delay`, `wait` |

### `tezload/engine/segments.py`

Splits a file into parts. Everything runs in one event loop, so no locks are needed.

| Name | Description |
|---|---|
| class `Segment` | Methods: `remaining` |
| class `SegmentMap` | Methods: `restore`, `states`, `done_bytes`, `done`, `next_work`, `accept` |

### `tezload/engine/transfer.py`

What HTTP and FTP downloads share: the part file, safe saving, progress and finishing.

| Name | Description |
|---|---|
| class `Store` | Methods: `update`, `save_progress` |
| class `Bucket` | Methods: `take` |
| class `Env` | Everything a transfer needs from the manager. Methods: `proxy_url` |
| class `SpeedMeter` | Average speed over the last few seconds. Methods: `update` |
| class `Transfer` | Methods: `done_bytes`, `restore`, `start_fresh`, `open_file`, `run_workers`, `save`, `report`, `throttle`, `finish` |
| async `wait_until_done(task)` | Keep waiting even when cancelled again. The caller must already be stopping. |
| async `run_to_end(work, on_cancel)` | When the caller is cancelled, still wait until `work` has ended. Threads cannot be cancelled, and a forgotten one could keep using a file that we want to move or delete. |
| `discard_part(item)` | Delete our own unfinished file, and nothing else. |


## `tezload/media`

### `tezload/media/formats.py`

Turns yt-dlp's answer into our own types. Shows only what the site really has.

| Name | Description |
|---|---|
| `protected()` |  |
| `is_live(info)` |  |
| `split_entry(url)` | (address, number of the video on that page) |
| `media_info(info, url)` |  |
| `explain(output)` | Find the reason in yt-dlp's error output. |

### `tezload/media/media_task.py`

One video or audio download. yt-dlp does the work inside a private folder next to the target.

| Name | Description |
|---|---|
| class `MediaTransfer` | Methods: `run` |
| `discard(item)` | Delete our own unfinished folder, and nothing else. |

### `tezload/media/probe.py`

Asks yt-dlp what a page offers, and builds the options that every yt-dlp run shares.

| Name | Description |
|---|---|
| async `probe_media(url, context, proxy, longest)` | Cancelling this ends yt-dlp and everything it started. |
| `check_web(url)` |  |
| `common_args(tools, private, url, context)` | Secrets go into a private file, because other programs can see a command line. |
| `netscape(cookies, url)` | The text format that yt-dlp reads. A cookie that could break the lines is left out. |

### `tezload/media/process.py`

Runs yt-dlp, Deno and ffmpeg: no window, no shell, and nothing left behind.

| Name | Description |
|---|---|
| async `running(args, cwd, env)` | Start a program. When the block ends, for any reason, its whole tree is gone. |
| async `read_lines(stream, use)` | Call `use` for each line. Never stops reading, so the program can never get stuck. |
| class `Output` |  |
| async `capture(args, cwd, env, limit, timeout)` | Run to the end and return what it printed. |
| async `stop_tasks(tasks)` |  |
| `tool_env(temp, proxy)` | The environment for a tool. The proxy goes here, because other programs can easily see a command line, and the proxy address may hold a password. |
| async `private_folder()` | A new folder for cookies and the tools' own temporary files. Always deleted afterwards. |
| async `clean_leftovers()` | Delete what a crash left behind. It can include a cookie file, so call this at start. |
| `delete_tree(folder)` | Files with secrets go first. Tries again, because virus scanners hold files for a moment. |

### `tezload/media/tools.py`

Finds yt-dlp, Deno and ffmpeg, and reports their versions.

| Name | Description |
|---|---|
| class `Tools` |  |
| `find_tools()` |  |
| `has_programs(folder, name)` |  |
| `folder_of(name)` | The first folder that has this tool. |
| `supplied_folder(name)` | The copy that came with the app. |
| `read_state()` | {"deno": {"current": {"folder", "version"} or None, "previous": the same}}. None means the copy that came with the app. A damaged file only means that this copy is used again. |
| `write_state(state)` |  |
| `can_roll_back(name)` |  |
| async `version_of(name, folder)` | Ask the program itself. None means that it does not work. |
| async `tool_status(check, proxy)` | check=True also asks the official release pages. A page that does not answer gives `latest=None`, so the other tools are still shown. |
| async `update_tool(name, progress, proxy)` |  |
| async `roll_back_tool(name)` | Use the version from before the last update. Calling it again goes forward again. |

### `tezload/media/updater.py`

Updates yt-dlp, Deno and ffmpeg from their official release pages.

| Name | Description |
|---|---|
| class `Source` |  |
| class `Release` |  |
| async `latest_release(name, proxy)` |  |
| async `update(name, progress, proxy)` |  |


## `tezload/grabber`

### `tezload/grabber/crawler.py`

The website grabber: walks through pages and reports the files that they link to.

| Name | Description |
|---|---|
| class `Grabber` | Methods: `run` |

### `tezload/grabber/filters.py`

Rules for the website grabber: which links to follow, and what robots.txt allows.

| Name | Description |
|---|---|
| `clean_link(base, link)` | A full http(s) address without a login or #part, written in one standard way. |
| `same_site(one, two)` | The same host and port. "www." and http/https make no difference. |
| `extension(url)` |  |
| `looks_like_page(url)` |  |
| `find_links(page, url)` | (address, may be a page) for every different link, in page order. |
| class `Robots` | robots.txt as described in RFC 9309, plus Crawl-delay. Methods: `everything`, `nothing`, `parse`, `allows` |


## `tezload/storage`

### `tezload/storage/db.py`

Opens the SQLite database and brings it up to date with numbered migrations.

| Name | Description |
|---|---|
| `open_database(path)` | The connection must stay on the thread that opened it. |

### `tezload/storage/logins.py`

Saved logins for sites and proxies, kept in Windows Credential Manager or, on Linux, in the keyring of the desktop.

| Name | Description |
|---|---|
| class `NoStore` | Linux: the desktop has no keyring, or the user did not unlock it. |
| `save_login(origin, login)` |  |
| `find_login(origin)` |  |
| `delete_login(origin)` |  |

### `tezload/storage/organising.py`

Saves categories, queues and settings.

| Name | Description |
|---|---|
| class `CategoryStore` | Methods: `all`, `save`, `remove` |
| class `QueueStore` | Methods: `all`, `save`, `remove` |
| class `SettingsStore` | Methods: `load`, `save` |

### `tezload/storage/repositories.py`

Reads and writes downloads. Cookies and passwords never come here.

| Name | Description |
|---|---|
| class `DownloadStore` | Methods: `together`, `add`, `update`, `save_progress`, `get`, `all`, `remove` |


## `tezload/ipc`

### `tezload/ipc/framing.py`

Message framing: a 4-byte length, then UTF-8 JSON. No Qt, so the native host starts fast.

| Name | Description |
|---|---|
| class `TooLarge` |  |
| `decode(body)` | Raises only ValueError, whatever the bytes are. |
| `encode(obj)` |  |
| `request_id(msg)` | The id for an error reply, or "" when the message has no valid one. |
| `read_frame(stream)` | The next body, or None at the end. After TooLarge, the next call reads the next message. |
| `write_frame(stream, body)` |  |
| class `FrameBuffer` | Collects bytes that arrive in any sizes and returns whole messages. Methods: `feed`, `next` |

### `tezload/ipc/pipe_client.py`

Talks to the running app over its named pipe, or over a Unix socket on Linux. No Qt: the native host uses this too.

| Name | Description |
|---|---|
| class `PipeError` | `code` is one of the error codes in docs/PROTOCOL.md. |
| `pipe_name()` |  |
| `exchange(body, timeout)` | Send one message and return the reply. Raises only PipeError, within the timeout. |
| `ask_to_show(timeout)` | Tell a running app to show its window. False when no app answers. |

### `tezload/ipc/pipe_server.py`

The app's side of the named pipe. Everything here runs on the Qt thread, except the engine.

| Name | Description |
|---|---|
| class `PipeServer` | Methods: `start`, `stop` |

### `tezload/ipc/protocol.py`

Message rules shared by the native host and the app. See docs/PROTOCOL.md.

| Name | Description |
|---|---|
| class `ProtocolError` |  |
| `check_url(value)` |  |
| `validate_request(msg)` | Return the message if it is safe to use, otherwise raise ProtocolError. |
| `success(request_id, data)` |  |
| `failure(request_id, code, message)` |  |

### `tezload/ipc/registration.py`

Tells the browsers where the native host is. Current user only, no admin rights needed.

| Name | Description |
|---|---|
| `register(host_exe, folder, root)` | Tell every browser. Returns the browsers that worked. |
| `unregister(root)` | Remove our keys, our manifest and the batch file. Nothing else is touched. |
| `host_path()` | The program the browser starts. From source this is a small script. |

### `tezload/ipc/unixsec.py`

The Linux side of winsec.py: who owns a process, and who serves a socket.

| Name | Description |
|---|---|
| `address(name)` |  |
| `process_sid(pid)` | The user that a process runs as. Raises OSError if we may not know. |
| `user_sid()` |  |
| `pipe_server_pid(connection)` |  |
| `allow_foreground(pid)` | Linux has no such permission: the desktop decides which window comes to the front. |
| `reserve_pipe(name)` | Make sure that nobody serves this name. Raises OSError when somebody does. |

### `tezload/ipc/winsec.py`

Small Windows security calls: who owns a process, and who serves a pipe.

| Name | Description |
|---|---|
| `process_sid(pid)` | The user (SID) a process runs as. Raises OSError if we may not know. |
| `user_sid()` |  |
| `pipe_server_pid(handle)` |  |
| `allow_foreground(pid)` | Without this, Windows does not let the running app bring its window to the front. |
| `reserve_pipe(name)` | Hold a pipe name, for this user only. Raises OSError when anyone else already has it. |


## `tezload/ui`

### `tezload/ui/about.py`

About, licences and the list of keyboard shortcuts.

| Name | Description |
|---|---|
| class `AboutDialog` |  |
| class `ShortcutsDialog` | Made from the real actions, so it can never be out of date. |

### `tezload/ui/add_dialog.py`

One form for three jobs: add a link, confirm a download from the browser, edit a download.

| Name | Description |
|---|---|
| class `AddDialog` | Methods: `for_confirm`, `late_info`, `for_edit`, `check`, `submit`, `close_quietly`, `done` |
| `replace_info(info, item)` | Keep the category that the engine saved when the check did not give one. |

### `tezload/ui/application.py`

Starts everything in the right order and stops it cleanly. Called by tezload/app.py.

| Name | Description |
|---|---|
| class `App` | The windows and the engine together. Tests give it a fake service and pipe. Methods: `start`, `quit`, `shut_down`, `session_ends` |
| `run(argv)` | argv: the arguments without the name of the program. |

### `tezload/ui/art.py`

Our own icons, drawn as SVG lines on a 24 x 24 grid and coloured to fit the theme.

| Name | Description |
|---|---|
| `icon(name, color, disabled)` | Drawn at every size that 100% to 200% scaling needs, so it stays sharp. |
| `app_icon()` |  |
| `logo(side)` | The app icon at any size, straight from the SVG. |
| `kind_icon(extension)` |  |

### `tezload/ui/batch_dialog.py`

Many links at once: typed patterns, pasted text, a text file, or links from a web page.

| Name | Description |
|---|---|
| class `LinksDialog` | The shared lower part: the list, the queue and the Add button. Methods: `finish_layout`, `submit` |
| class `BatchDialog` | Methods: `read` |
| class `ChooseLinksDialog` | The browser sent the links of a page. Nothing is added before the user says so. |

### `tezload/ui/bridge.py`

Connects the engine thread to the UI thread, in both directions.

| Name | Description |
|---|---|
| `readable(err)` | A text for the user. Unknown errors are not shown, because they can contain a link. |
| class `Bridge` | Methods: `emit_event`, `call`, `run`, `close` |

### `tezload/ui/browser_setup.py`

Steps for adding the browser extension, with a live "Connected" line.

| Name | Description |
|---|---|
| class `BrowserSetup` | Methods: `showEvent`, `hideEvent`, `repair_connection` |
| class `BrowserDialog` |  |

### `tezload/ui/categories_dialog.py`

Which file types belong to which folder.

| Name | Description |
|---|---|
| `read_extensions(text)` | "ZIP, .rar *.7z" becomes zip, rar and 7z. |
| class `CategoriesDialog` | Methods: `build_form`, `title_of`, `new_draft`, `can_delete`, `show_draft`, `read_draft`, `problem` |

### `tezload/ui/controller.py`

What the app knows (list, categories, queues, settings) and what it can do. No windows here.

| Name | Description |
|---|---|
| class `Controller` | Methods: `load`, `refresh_lists`, `on_event`, `category`, `queue`, `category_for`, `folder_for`, `known_extensions`, `active_count`, `pause`, `resume`, `restart`, `remove`, `move`, `step`, `set_category`, `open_file`, `open_folder`, `copy`, `save_settings` |
| `full_path(item)` |  |
| `can_pause(status)` |  |
| `can_resume(status)` |  |
| `needs_link(item)` |  |

### `tezload/ui/details.py`

The panel under the list: facts, live connections and the speed of one download.

| Name | Description |
|---|---|
| class `SegmentView` | The whole file as one bar. Every connection fills its own part. Methods: `show_row`, `paintEvent` |
| class `SpeedGraph` | Methods: `show_row`, `paintEvent` |
| class `DetailsPanel` | Methods: `retranslate`, `show_network`, `show_row`, `resizeEvent` |

### `tezload/ui/formats.py`

Choosing video and audio formats. No Qt here.

| Name | Description |
|---|---|
| `group(formats, name)` | One group, best quality first. |
| `audio_choices(formats, video)` | All sound formats, the best partner for this video first. |
| `default_format(formats)` | The best picture up to 1080p, or else the smallest larger one, or else the best sound. |
| `quality(item)` |  |
| `codec(name)` | The short names that people know. |
| `codecs(item)` |  |
| `describe(picked, convert)` | One line for the formats that were picked, for example "1080p60 · MP4 · H.264 + AAC". |
| `is_lossless(item)` |  |

### `tezload/ui/formatting.py`

Sizes, speeds, times and dates as short texts.

| Name | Description |
|---|---|
| `size(count)` |  |
| `speed(rate)` |  |
| `network(rate)` | Also in Mbit/s, because internet providers sell their speed in that unit. |
| `duration(seconds)` |  |
| `clock(seconds)` | Length of a video: 1:02:03 or 4:05. |
| `when(iso)` | A saved UTC time, shown in local time. |
| `percent(done, total, status)` |  |

### `tezload/ui/grabber_dialog.py`

Website grabber: follow the links of a site, show the files, download the chosen ones.

| Name | Description |
|---|---|
| class `GrabberDialog` | Methods: `start_grab`, `stop_grab`, `done` |

### `tezload/ui/i18n.py`

Texts in English, Hindi and Gujarati. The JSON files are read once, when the app starts.

| Name | Description |
|---|---|
| `language()` |  |
| `set_language(code)` |  |
| `tr(key)` |  |
| `tr_error(text)` | Translate a message of the engine. A text we do not know is shown unchanged. |

### `tezload/ui/link_list.py`

A list of links with checkboxes and filters, for batches, page links and the grabber.

| Name | Description |
|---|---|
| class `Link` |  |
| class `LinkModel` | Methods: `set_links`, `add_links`, `set_filter`, `check_shown`, `toggle`, `chosen`, `rowCount`, `columnCount`, `headerData`, `flags`, `data`, `setData` |
| class `LinkList` | Methods: `set_urls`, `urls` |
| `make_link(url, text, name, size)` |  |

### `tezload/ui/main_window.py`

The main window: sidebar, download list, details and all actions.

| Name | Description |
|---|---|
| class `MainWindow` |  |

### `tezload/ui/make_icons.py`

Draws tezload.ico and the PNG icons from tezload.svg.

| Name | Description |
|---|---|
| `ico_bytes(images)` | An .ico file is a small table followed by the pictures. PNG pictures are allowed. |
| `main()` |  |

### `tezload/ui/model.py`

The download list. It sorts and filters by itself, which is much faster in Python than a QSortFilterProxyModel that asks one question for each row.

| Name | Description |
|---|---|
| `shown_name(item)` | The name is empty until the server has told us, for links that were added together. |
| `is_private(item)` | From a private browser window: kept in memory only, and marked by a negative ID. |
| class `Column` |  |
| class `Row` | Methods: `active`, `percent` |
| class `Filter` | Methods: `test` |
| `status_text(row)` |  |
| class `DownloadModel` | Changes are collected and shown together, a few times per second. Methods: `load`, `apply`, `flush`, `set_filter`, `sort`, `row_at`, `place_of`, `get`, `total_speed`, `counts`, `can_reorder`, `rowCount`, `columnCount`, `headerData`, `data`, `flags`, `mimeTypes`, `mimeData`, `supportedDropActions` |
| `index_in_queue(model, row)` | 1, 2, 3... for people, instead of the saved order numbers. |
| `ids_from(data)` |  |

### `tezload/ui/patterns.py`

Links from text, and batch patterns such as file[01-20].zip or part[a-f].bin. No Qt here.

| Name | Description |
|---|---|
| `is_full_folder(path)` | D:\Downloads or \\server\share, but not a folder relative to somewhere else. On Linux /home/me/Downloads. |
| class `TooManyLinks` | The pattern would make more links than the limit. |
| `expand(link, limit)` | Every link that a pattern stands for. A link without a pattern gives itself. |
| class `FoundLinks` |  |
| `read_links(text, limit)` | Find all links in pasted text or a text file, expand patterns and drop repeats. |
| `name_of(url)` | A first guess of the file name, until the server tells us the real one. |
| `extension_of(url_or_name)` |  |
| `clipboard_link(text, extensions)` | The copied link, but only when it is one supported link to a known kind of file. |
| `with_scheme(text)` | People type "example.com/file.zip" and mean https. |
| `site_of(url)` | scheme://host:port without the path, for saving a login. |

### `tezload/ui/progress_window.py`

One download in its own window, from the start until the file can be opened.

| Name | Description |
|---|---|
| class `ProgressWindow` | Closing it changes nothing: the download goes on, and the main window can show it again. Methods: `row`, `retranslate`, `refresh` |
| `side_by_side(window, number)` | Several windows must not hide each other completely. |

### `tezload/ui/questions.py`

Short questions about downloads.

| Name | Description |
|---|---|
| `ask_duplicate(parent, name, found, slot)` | Only offers what makes sense here. None means: back to the form. |
| `ask_file_changed(control, item, parent)` |  |
| `ask_remove(control, items, parent, everything)` | Deleting files is a second, separate choice, and it is never on by default. |
| class `RefreshLinkDialog` | The link does not work any more. A new link to the same file continues the download. Methods: `send` |
| class `SpeedLimitDialog` | For one or more downloads, or for all of them together. |
| `limit_box(rate)` |  |
| `limit_value(box)` |  |

### `tezload/ui/queues_dialog.py`

Queues and their timetable, and the 60 second countdown before the PC sleeps or shuts down.

| Name | Description |
|---|---|
| class `ListEditor` | A list on the left and a form on the right. Changes are kept until Save is pressed. Methods: `build_form`, `show_draft`, `read_draft`, `problem`, `title_of`, `new_draft`, `can_delete`, `start_with`, `add_new`, `ask_delete`, `save_all` |
| class `QueuesDialog` | Methods: `build_form`, `title_of`, `new_draft`, `can_delete`, `show_draft`, `read_draft`, `problem` |
| class `FinishDialog` | Counts down before the app closes or the PC sleeps or shuts down. Methods: `show_seconds`, `done` |

### `tezload/ui/settings_dialog.py`

All settings, saved logins and the video tools.

| Name | Description |
|---|---|
| `theme_box(current)` |  |
| `language_box(current)` |  |
| `proxy_problem(address)` | Only what the engine can use: http, https, socks5 and socks5h. |
| class `SettingsDialog` | Methods: `show_page`, `save_login`, `delete_login`, `submit` |

### `tezload/ui/sidebar.py`

The list on the left: status, categories and queues, each with a number.

| Name | Description |
|---|---|
| `queue_name(queue)` | The main queue has a fixed English name in the database, so it is translated here. |
| `category_icon(category)` |  |
| class `Sidebar` | Methods: `fill`, `show_running`, `show_counts`, `current_key`, `select`, `dragEnterEvent`, `dragMoveEvent`, `dropEvent` |

### `tezload/ui/system.py`

Small jobs of the desktop. They all block, so call them through Bridge.run().

| Name | Description |
|---|---|
| class `FileGone` |  |
| class `NotSure` | A program without the internet mark. It would start without any warning. Linux has no such mark, so there TezLoad always asks. |
| `open_path(path, sure)` | Open a finished file or a folder. Windows itself warns before it runs a marked program. |
| `show_in_folder(folder, name)` |  |
| `read_text(path, limit)` | Read a list of links in any usual text encoding. |

### `tezload/ui/table.py`

The view of the download list, with the progress bar and drag and drop.

| Name | Description |
|---|---|
| `status_color(status)` |  |
| class `ProgressDelegate` | Methods: `paint` |
| class `StatusDelegate` | Methods: `initStyleOption` |
| class `DownloadTable` | Methods: `selected_ids`, `select_id`, `keyPressEvent`, `dragEnterEvent`, `dragMoveEvent`, `dragLeaveEvent`, `dropEvent`, `drop_ids`, `paintEvent` |

### `tezload/ui/theme.py`

Our own colours, for light and dark, and the style sheet made from them.

| Name | Description |
|---|---|
| class `Colors` |  |
| `colors()` |  |
| `wanted()` |  |
| `apply(wanted)` | wanted: system, light or dark. |
| `setup(app)` |  |
| `style_sheet(c)` |  |

### `tezload/ui/tray.py`

The icon next to the clock, and notifications.

| Name | Description |
|---|---|
| class `Tray` | Methods: `start`, `retranslate`, `say`, `offer_link` |

### `tezload/ui/video_dialog.py`

Video and audio from a web page: look it up, pick a quality, download.

| Name | Description |
|---|---|
| class `VideoDialog` | Methods: `look`, `cancel_look`, `show_info`, `picked`, `options`, `submit`, `done` |

### `tezload/ui/widgets.py`

Small building blocks used by the main window and all dialogs.

| Name | Description |
|---|---|
| `themed_icon(name, role)` |  |
| class `Bindings` | Remembers which text and icon belongs where, so both can change while the window is open. Methods: `text`, `icon`, `refresh_texts`, `refresh_icons` |
| `plain_tip(text)` | Tooltips understand HTML by themselves. A file name must never be read as HTML. |
| `menu_text(text)` | A "&" in a name must not become a keyboard shortcut. |
| `label(text, role, wrap)` |  |
| `set_role(widget, role, name)` |  |
| `button(text, slot, kind, icon)` |  |
| `named(widget, name, tip)` | Give a control the name that a screen reader says. |
| `row(stretch)` | Widgets side by side. None is an empty space that grows. |
| `form()` |  |
| `add_field(layout, text, widget, focus)` | A form row. The label is also the accessible name of the control. |
| `combo(items, current)` |  |
| `choose(box, value)` | Select by value. Qt's findData does not compare Python objects reliably. |
| `line()` |  |
| `pick_folder(parent, start)` |  |
| `pick_open_file(parent, title, kinds)` |  |
| `pick_save_file(parent, title, name, kinds)` |  |
| class `FolderEdit` | Methods: `path`, `set_path` |
| class `Notice` | A coloured line with a message, an optional button and a close button. Methods: `say` |
| class `Dialog` | Base of all dialogs. They never block: open them with show() and listen to `finished`. Methods: `footer`, `show_error`, `clear_error`, `ask`, `present` |
| class `Question` | Asks one thing. `answered(key, box_is_checked)`; closing it gives the key "cancel". Methods: `showEvent` |
| `confirm(parent, title, text, yes, slot, details, danger)` | Ask before something that cannot be undone. Cancel is the default button. |

### `tezload/ui/wizard.py`

The first start: language and look, download folder, browser extension.

| Name | Description |
|---|---|
| class `Wizard` | Methods: `finish`, `reject` |


## `native_host`

### `native_host/host.py`

Native messaging host: passes checked messages from the browser to the app, and answers back.

| Name | Description |
|---|---|
| `write_log(kind, result)` | Only the message type and an error code. Never links, cookies or ids. |
| class `Host` | Methods: `run`, `serve`, `refuse`, `send` |
| `main()` |  |


## `packaging`

### `packaging/build.py`

Builds the app and the installer: .venv/Scripts/python.exe packaging/build.py

| Name | Description |
|---|---|
| class `BuildError` |  |
| `run(command)` |  |
| `copy_extension(source, target)` | Copy only the files a browser needs, and make sure that none is missing. |
| `refuse_private_files(folder)` |  |
| `host_manifest()` | The same content as ipc/registration.py. The installer fills in the path of the host. |
| `build_app()` |  |
| `modules_in(exe)` |  |
| `check_app(app)` | Start the finished programs with a private data folder and look at what they do. |
| `check_host(exe, environment)` |  |
| `ensure_compiler()` | Inno Setup, unpacked inside the project. Nothing goes into system folders. |
| `compiler_command(compiler, test_root)` |  |
| `size_of(path)` |  |
| `main()` |  |

### `packaging/bundle_rules.py`

Which files go into the packaged app. Used by tezload.spec.

| Name | Description |
|---|---|
| `wanted(name, source)` |  |
| `version_tuple(version)` |  |

### `packaging/fetch_tools.py`

Puts yt-dlp, Deno and ffmpeg in build/tools, in the exact versions of tools.lock.json.

| Name | Description |
|---|---|
| class `ToolError` |  |
| `load_lock(path)` |  |
| `tools_here()` | The tools for the system that this runs on. |
| `open_link(url)` |  |
| `sha256(path)` |  |
| `fetch(tool, cache, open_url)` | Return the checked file, from the cache or from the internet. |
| `unpack(tool, source, out)` | Take only the files named in the lock file. Their paths inside the archive are never used. |
| `prepare(out)` | Fill the folder with fresh, checked copies of every tool. |
| `main()` |  |

### `packaging/linux/deb.py`

Makes the package for Ubuntu: tezload_VERSION_amd64.deb. Started by ../build.py on Ubuntu.

| Name | Description |
|---|---|
| `build(app, tools, extension, work, out)` |  |
| `needed_packages(home, work)` | Let the official tool of Debian find which packages contain the libraries that we use. |

### `packaging/notices.py`

Writes THIRD_PARTY_NOTICES.txt: every program and library we ship, with its licence and source.

| Name | Description |
|---|---|
| `shipped_packages()` | The packages the app needs, and the ones those need. Test tools are not included. |
| `create()` |  |
| `write(path)` |  |

### `packaging/self_check.py`

Runs inside the packaged app before the app. It does nothing unless build.py asks for a check:


## `extension`

The extension has no classes. These are the functions that a module exports, with the comment above them.

### `extension/lib/app.js`

Talking to the TezLoad app through the native host. Message rules: docs/PROTOCOL.md.

| Name | Description |
|---|---|
| `errorText(error)` |  |
| `within(promise, ms)` | Rejects when the promise takes longer than `ms`. |
| async `askApp(type, fields = {})` | Always resolves: {ok: true, data} or {ok: false, error: {code, message}}. |
| async `connect()` | Says hello and returns what the popup shows about the app. |

### `extension/lib/capture.js`

Catching browser downloads. The one rule: unless the app says "accepted", the browser keeps the file.

| Name | Description |
|---|---|
| `onCreated(item)` |  |
| `onDeterminingFilename(item, suggest)` | Fires before a "Save As" window opens. That window waits until suggest() is called. |
| async `recover(minAge)` | Resumes downloads that a stopped worker left paused. |
| `watchRequest({ requestId, method, url, type })` |  |
| `rememberBypass(url)` |  |

### `extension/lib/cookies.js`

Reads the cookies one link needs, from the right cookie store.

| Name | Description |
|---|---|
| async `cookiesFor({ url, page, tabId, incognito = false })` |  |
| async `cookiesForAll(urls, { page, tabId, incognito })` | For a list of links: the cookies of its first 30 sites, each cookie once. The app sends each only to its own site. |

### `extension/lib/formats.js`

Turns the app's format list into groups and labels a person can read. No chrome.* calls here.

| Name | Description |
|---|---|
| `codecName(codec)` |  |
| `sizeText(bytes)` |  |
| `groupFormats(formats)` |  |
| `checkChoice(choice)` | Checks a choice that came from a content script. Returns the fields for add_media, or null. |

### `extension/lib/links.js`

Finding and cleaning the links of a page.

| Name | Description |
|---|---|
| `collectLinks(onlySelected)` | Runs INSIDE the page (chrome.scripting), so it must not use anything from outside itself. |
| `mergeLinks(lists, pageUrl = "")` | Joins the lists of all frames: no duplicates, no page anchors, only safe links. |
| `linkKind(url)` |  |

### `extension/lib/media.js`

Decides which network answers are video or audio. No chrome.* calls here.

| Name | Description |
|---|---|
| `header(details, name)` |  |
| `classifyMedia(details)` | Returns {kind: "hls" \| "dash" \| "file", url, name, ext, size, type}, or null. |
| `addMedia(list, item)` |  |
| `startsNewPage(details)` | True when this answer replaces the page in the tab (and is not just a download). |

### `extension/lib/rules.js`

Link checks, site matching and the "should TezLoad take this?" rules. No chrome.* calls here.

| Name | Description |
|---|---|
| `isGoodUrl(value)` |  |
| `hostOf(value)` |  |
| `withoutHash(value)` |  |
| `cleanSite(text)` | Turns "https://Example.com/x" or "*.example.com" into "example.com"; null if it is not a site. |
| `onSite(url, sites)` | True when the address is on one of the sites or on a subdomain of one. |
| `extensionOf(name)` | The last extension in a name, such as "zip". |
| `urlFileName(url)` |  |
| `mimeOf(value)` |  |
| `fileType({ fileName, url, mime })` |  |
| `cleanSettings(saved)` | Saved settings may be old or damaged. This always returns a complete, valid set. |
| `isBlocked({ url, referrer }, settings)` |  |
| `rulesAllow(file, settings)` |  |
| `referrerFor(target, page)` | Like the browser's normal policy: other sites learn only the site name, not the page. |

### `extension/lib/state.js`

The worker can stop at any moment, so everything it must remember is in chrome.storage.

| Name | Description |
|---|---|
| `update(key, fallback, change)` | Changes one session value. `change` returns the new value, or undefined to leave it. |
| `read(key, fallback)` |  |
| `forget(keys)` |  |
| async `getSettings()` |  |
| `changeSettings(change)` |  |

### `extension/lib/video.js`

The quality list: ask the app about the page first, and about detected media only if that fails.

| Name | Description |
|---|---|
| async `startProbe(tab, frame, { mediaId, ahead, fresh } = {})` |  |
| async `getFormats(tabId, token)` |  |
| async `addMedia(tabId, token, choice)` |  |

---
Previous: [Database ER diagram](../06-diagrams/database-er-diagram.md) · [All documents](../README.md) · Next: [Functions](functions.md)
