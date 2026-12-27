# Step 5: URL processing

## Objective

Accept good links, refuse bad ones, and make a safe file name.

## Concepts

- **Untrusted input:** everything that comes from outside, from people or from servers.
- **Path traversal:** an attack with a name such as `../../start.bat` that leaves your folder.

## Files

`minidl/links.py`, `tests/test_links.py`

## Steps

**1.** Write `links.py` with one error class and three functions.

| Name | Gets | Returns | What it does |
|---|---|---|---|
| `BadLink` | | | An error whose text is shown to the user |
| `check_link` | Text | The link | Cut spaces at both ends. Refuse spaces and control characters inside. Cut it with `urlsplit`. Refuse a bad port, a missing host, and everything but `http` and `https` |
| `safe_name` | Any text | A name | Turn `\` into `/` and keep what stands after the last one. Replace forbidden characters with `_`. Cut dots and spaces at the end. Put `_` before reserved names. At most 180 characters. Nothing left: `download` |
| `name_from` | Link | A name | Take the last piece of the path, decode it with `unquote`, and give it to `safe_name` |

```
  "https://example.com/My%20File.pdf?key=1"
        |  urlsplit(...).path
        v
  "/My%20File.pdf"
        |  last part, then unquote
        v
  "My File.pdf"
        |  safe_name
        v
  "My File.pdf"
```

- `check_link` uses `urlsplit` of Python and not a regular expression. Links are more complicated than they look.
- `safe_name` keeps only what stands after the last `/`. After that no name can lead to another folder.
- `CON` is reserved on Windows since the time of DOS.

**2.** The tests.

In `tests/test_links.py`:

| Input | Expected |
|---|---|
| ` https://example.com/a.zip ` | The link without the spaces |
| empty, `file:///etc/passwd`, `https://`, `http://a:99999/`, `http://a b/` | `BadLink` for each |
| `../../start.bat` as a name | `start.bat` |
| `CON.txt` | `_CON.txt` |
| `...` | `download` |
| `https://example.com/My%20File.pdf?key=1` | `My File.pdf` |

Put the links into one test and the names into another.

```bash
.venv/Scripts/python.exe -m pytest -q tests/test_links.py
```

## Expected result

`2 passed`.

## Common mistakes

- Calling `unquote` after cutting at `/`? Here it is done after the cut, so `%2F` becomes a `/` later. That is why `safe_name` cuts again.
- Showing the user a Python error instead of a sentence.

## Check list

- [ ] You tried three strange names of your own.
- [ ] No function in this file uses network or disk.

**In TezLoad:** `ipc/protocol.py`, `engine/net.py` and `engine/files.py` also handle logins inside links, hidden marks that turn text around, and long names: [URL processing](../03-core-components/url-processing.md).

---
Previous: [Step 4: Application foundation](04-application-foundation.md) · [All documents](../README.md) · Next: [Step 6: Download engine](06-download-engine.md)
