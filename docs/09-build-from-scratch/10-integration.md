# Step 10: Integration

## Objective

Connect both threads. After this step you have a working program.

## Concepts

- **Event loop:** it runs the coroutines of one thread.
- **Future:** a box for an answer that comes later.

## Files

`minidl/service.py`, `minidl/__main__.py`, `run.py`

## The plan

```
  window thread                      engine thread
  -------------                      -------------
  service.start() -----------------> asyncio.run(_main)
        waits for "ready" <--------- store, manager are there
  service.call("add", link) -------> manager.add(link)
        |                                 |
        |  goes on at once                v
  window.told  <-------------------- tell(copy of the item)
  service.stop() ------------------> end.set() --> manager.close() --> database closed
        waits for the end <--------- thread ends
```

## Steps

**1.** The service.

A class `Service` with these parts:

| Part | What it does |
|---|---|
| `start` | Starts the thread and waits for "ready" |
| `call` | Gets the name of a method of the manager and its values, and returns a `Future` |
| `stop` | Tells the loop to end, and waits for the thread |
| `_main` | The coroutine of the thread: open the store, make the manager, say "ready", wait for the end, close the manager, close the database |

- `run_coroutine_threadsafe` is the only correct way to give a coroutine to a loop on another thread.
- The database is opened **inside** `_main`, so it belongs to the engine thread.
- The order at the end: pause the downloads (they save), then close the database.

**2.** The start.

In `__main__.py`, a function `main`: start the log, make the `QApplication`, the service and the window, start the service, load the list, show the window, and run Qt. Stop the service at the end, also after an error.

The service needs a function that sends the signal of the window, and the window needs the service. Who is first? Make the service first, with a small function that looks for the window only when it is called. It is called only after `service.start()`.

**3.** A file that a packaging tool can start (needed in step 12): `run.py` only imports `main` and calls it.

**4.** Start:

```bash
.venv/Scripts/python.exe -m minidl
```

## Expected result

The window opens. Add a link, pause, resume. Close the window in the middle of a download and start again: it is there, with "paused". The files go to your folder `Downloads`; list and log are in `.minidl` in your home folder.

## Tests

`test_from_link_to_file` in step 11 uses window, service, engine and database together.

## Common mistakes

- Calling `add` of the manager directly from the window. It returns a coroutine that nobody runs.
- Forgetting `service.stop()`. The program does not end, because the thread still lives.
- Asking a `Future` for its result in the window thread. It waits, and the window freezes.

## Check list

- [ ] The window reacts while a large file loads.
- [ ] After a restart, "Resume" continues and does not start from zero.

**In TezLoad:** errors of a call come back to the window that asked, and a lock file makes sure that only one engine runs: [Application lifecycle](../02-architecture/application-lifecycle.md). Here, two copies at the same time would disturb each other.

---
Previous: [Step 9: User interface](09-user-interface.md) · [All documents](../README.md) · Next: [Step 11: Testing](11-testing.md)
