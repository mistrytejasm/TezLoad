# Many links at once

**Status:** Implemented.

## Overview

Add up to 5000 links in one step: from a pattern, from pasted text, from a text file, or from a web page.

## For the user

**Add many links** (Ctrl+B): paste anything that contains links, or write a pattern.

| Pattern | Links |
|---|---|
| `https://example.com/file[01-20].zip` | file01.zip to file20.zip |
| `https://example.com/part[a-f].bin` | parta.bin to partf.bin |
| `https://example.com/[1-3]/[a-b].jpg` | 6 links |

**From a page:** right-click in the browser and choose the entry for all links, or use the popup of the extension. You see a list with filters by type and text.

![Links of a page](../images/links.png)

## Inside

```
  text -----> read_links()      finds links in each line, removes a dot at the end
                 |
                 v
              expand()          patterns; counts first, then builds
                 |
                 v
  page ---> ChooseLinks --> list with check boxes
                 |
                 v
              Engine.add_many   groups of 100, one database transaction each
                 |
                 v
              main queue or the chosen one
```

**Sequence:** window -> `Bridge.call("add_many")` -> 100 rows -> pause for other tasks -> next 100 rows -> `fill`.

**Data flow:** text -> `FoundLinks` -> list of links -> rows in `downloads`, still without a name. The name comes when the download starts, because asking 5000 servers at once would take long and be impolite.

## Source

| Part | File | Name |
|---|---|---|
| Text and patterns | `tezload/ui/patterns.py` | `read_links`, `expand` |
| Window | `tezload/ui/batch_dialog.py` | - |
| List | `tezload/ui/link_list.py` | - |
| Links of a page | `extension/lib/links.js`, `extension/links.js` | - |
| Adding | `tezload/core/engine.py` | `Engine.add_many` |

## In the source

**In the source:** `expand` in `tezload/ui/patterns.py`.

It finds each pattern such as `[01-20]` in the link, makes the list of its values, and combines them with the rest of the link.

`file[1-999999999].zip` would fill the memory. So the number is calculated before a single link is made. `itertools.product` combines several patterns.

**In the source:** `Engine.add_many` in `tezload/core/engine.py`.

It checks all links first, removes doubles, and then adds them in groups of 100.

Saving each link alone would mean 5000 waits for the disk. One transaction for 100 links is a compromise: quick, and `asyncio.sleep(0)` lets running downloads work in between.

## Dependencies

The standard library (`re`, `itertools`).

## Failures

| Situation | Reaction |
|---|---|
| Lines without a link | They are counted and shown |
| More than 5000 | Only the first 5000, with a message |
| The same link twice | Used once |
| `http://[::1]/file` | Not a pattern: that is an IPv6 address |

**Missing:** no step such as `[0-100:10]`.

## Build it

Write `expand` with tests first; it needs no window and no network. **Common mistakes:** losing the zeros of `01`; building the list before checking its size.

**Tests:** `tests/ui/test_patterns.py`, `test_b5_many_links`, `test_a_very_long_list_is_quick_and_safe_to_repeat`.

---
Previous: [When everything is finished](when-finished.md) · [All documents](../README.md) · Next: [Website grabber](website-grabber.md)
