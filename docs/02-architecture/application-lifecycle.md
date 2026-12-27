# Application lifecycle

What happens between the double-click and the exit. The code is in `tezload/ui/application.py`.

## Start

```
 user        app.py / run()          EngineService          Engine           windows
  |               |                       |                   |                 |
  | double-click  |                       |                   |                 |
  |-------------->| ask_to_show()         |                   |                 |
  |               |  another copy? yes --> its window comes up, this one ends   |
  |               | no                    |                   |                 |
  |               | QApplication, theme   |                   |                 |
  |               | start() ------------->| new thread        |                 |
  |               |                       | lock engine.lock  |                 |
  |               |                       | open_database()   |                 |
  |               |                       |------------------>| load the list   |
  |               |                       |                   | run_clock()     |
  |               |<------- ready --------|                   |                 |
  |               | App(bridge, PipeServer) ----------------------------------->|
  |               | pipe.start()          |                   |                 |
  |               | control.load() ------------- snapshot --->|                 |
  |               |<--------------- copies of everything -----|                 |
  |               | window.show_up() ------------------------------------------>| visible
  |<--------------------------------------------------------------------------- |
```

1. **Is TezLoad already running?** `_show_running_app` sends the message "show" through the pipe. If a copy answers, its window
   comes to the front and the new process ends at once. Qt is loaded, but no engine is started.
2. **Qt starts**, with the theme and the icon. On Ubuntu the X11 mode is chosen, because Wayland does not let an app bring its
   own window to the front.
3. **The engine thread starts.** `InstanceLock` locks the file `engine.lock`. If that fails, another copy may just be starting, so
   the message "show" is tried ten more times.
4. **The database is opened** and, if needed, updated. On the very first start, five categories and the settings are created.
5. **The list is loaded.** A download that was running when the app ended is set to "paused".
6. **Background work begins** (`Engine.run_clock`): delete leftovers of a crash, watch the schedules every 5 seconds, measure the
   network speed every second.
7. **The pipe server starts**, so the browser can reach the app.
8. **The window appears** when the first snapshot is there, and after 4 seconds in any case. The first start opens the welcome steps.

**In the source:** `App.start` in `tezload/ui/application.py`.

It sets the theme, starts the tray icon and the pipe server (with a message if that fails), and asks the engine for the first snapshot. A timer of 4 seconds is a safety net: even if the engine never answered, the user would see a window with an error and not nothing.

## Configuration

There is no configuration file. The user's settings are in the database (`Settings` in `core/models.py`). Fixed numbers of the
engine are in `engine/config.py`. A few environment variables exist for developers. All of them are listed in
[Configuration](../07-code-reference/configuration.md).

## Ready

The app is ready when `Controller.loaded` is sent. Events that arrive while the snapshot is on its way are kept and used
afterwards, so nothing is lost:

**In the source:** `Controller._loaded` in `tezload/ui/controller.py`.

First the list and the other data of the snapshot are used, then the early events in their order, and only then the window counts as ready.

## Stop

```
  Exit / sign-out / SIGTERM (Ubuntu) / the installer
        |
        v
  App.quit()          hide all windows, leave the Qt loop
        |
        v
  App.shut_down()
        |-- 1. close the pipe             no new work from the browser
        |-- 2. EngineService.stop()
        |        |-- cancel schedules, countdown, grabber
        |        |-- pause every running download      (each saves its position)
        |        |-- delete unfinished private downloads
        |        |-- close the database
        |        `-- release engine.lock, the thread ends
        `-- 3. Bridge.close()             the helper threads end
```

The order matters. If the database were closed first, the downloads could not save their positions. If the pipe stayed open, the
browser could hand over a download that nobody would load.

Closing the window with X is not a stop: with the setting "Closing the window keeps TezLoad running", it only hides.

## What if it does not stop cleanly?

After a crash or a power cut nothing of the list above runs. That is planned for: positions are saved every second, the lock is
released by the system, and leftovers are deleted at the next start. See [Pause and resume](../03-core-components/pause-resume.md).

---
Previous: [Directory structure](directory-structure.md) · [All documents](../README.md) · Next: [Component architecture](component-architecture.md)
