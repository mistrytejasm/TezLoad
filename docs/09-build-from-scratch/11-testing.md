# Step 11: Testing

## Objective

Prove that a file is correct, also after a pause, an error and a restart.

## Concepts

- **Fixture:** a preparation that pytest makes for a test.
- **Test server:** a small web server on your own PC. No internet is needed, and it can fail on command.

## Files

`tests/conftest.py`, `tests/test_download.py`, `tests/test_window.py`

## The plan

```
  pytest
    |
    +-- starts a small server on your own PC, 2 MB of known bytes
    |        ^
    |        | errors? slow? changed file?   <-- switches
    |        v
    +-- Manager + engine --> file in a temporary folder
    |                              |
    |                              v
    `-- are all bytes the same as on the server?  yes --> passed
```

## Steps

**1.** A server with switches.

In `conftest.py`, build a server with `ThreadingHTTPServer` of Python. It offers 2 MB of known bytes, called `DATA`, and answers range requests with 206, `Content-Range` and an ETag. If `If-Range` does not fit the ETag, it sends the whole file with 200. Two fixtures: `site` starts and stops the server, `private_home` sets `MINIDL_HOME` to a temporary folder. The server has these switches:

| Switch | Effect |
|---|---|
| `errors` = 2 | The next two answers are "503 busy" |
| `ranges` = no | The server cannot send parts |
| `etag` = another text | The file "has changed" |
| `delay` = 0.02 seconds for each piece | Slow, so there is time to pause |

Give `private_home` the option `autouse`: it then runs for every test, and none can touch your real list.

**2.** The engine and the manager.

In `tests/test_download.py`:

| Test | What it checks |
|---|---|
| `test_parts_cover_every_byte_once` | `split` for 1, 1000, 300 000 and 2 000 003 bytes: no gap, no overlap |
| `test_download` | Same bytes, and 4 parts |
| `test_pause_and_resume` | Pause in the middle, continue, same bytes |
| `test_pause_before_the_start` | Pause directly after adding. It must not hang |
| `test_changed_file_is_refused` | Another ETag after a pause: failed, and no finished file |
| `test_without_ranges` | One connection, same bytes |
| `test_retry_and_give_up` | Two errors: it works. Always errors: `Failed` with "503" |
| `test_queue_limit_and_same_name` | Three downloads: two run, one waits. Three different names |
| `test_restart_of_the_app` | Close everything in the middle, open it again, continue, same bytes |

- Most tests end with the same question: are the bytes equal to `DATA`? The state "done" alone proves nothing.
- Write a helper `until` that waits for something to happen, with a limit of 15 seconds. A fixed wait of 2 seconds would be too short on one PC and too long on another.
- In `test_retry_and_give_up`, the waiting time is replaced, so the test does not really wait.

**3.** The whole program.

In `tests/test_window.py`, one test `test_from_link_to_file`: type nonsense and expect a message; type the link of the server and wait for "done"; compare the bytes; remove the row and wait until the table is empty.

**4.** Run them:

```bash
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -m ruff check .
```

## Expected result

`12 passed`, in about 6 seconds, and "All checks passed!".

## Common mistakes

- **`waitUntil` and `None`:** `qtbot.waitUntil` treats a function that returns `None` as successful. A test of ours failed because of this: the table was still empty, and the check returned `None`. The helper `status()` therefore always returns a text.
- Tests that need the internet. They fail when a website is changed.
- Never seeing a test fail. Leave out the renaming once, and look.

## Check list

- [ ] You broke the code on purpose, and a test noticed it.
- [ ] The tests also pass three times in a row.

**In TezLoad:** the same idea with a larger server and random inputs: [Testing strategy](../08-testing/testing-strategy.md).

---
Previous: [Step 10: Integration](10-integration.md) · [All documents](../README.md) · Next: [Step 12: Packaging](12-packaging.md)
