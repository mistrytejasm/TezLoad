# Website grabber

**Status:** Implemented. Pages that build their content with JavaScript are not supported.

## Overview

The grabber visits the pages of a website, collects the files they link to, and lets you choose. Useful for a course page with 80 PDF files.

## For the user

1. **Website grabber** (Ctrl+G), enter the start page.
2. Depth: 0 is only this page, 1 also the pages it links to.
3. Types, for example `pdf, zip`. Empty means every file.
4. Start. Choose the files and add them to a queue.

## Inside: breadth-first search

```
  waiting pages (first in, first out)          seen addresses
  +----------+----------+----------+           { start, a, b, file.pdf ... }
  | page a:1 | page b:1 | page c:2 |
  +----+-----+----------+----------+
       |
       v
  robots.txt allows it? -- no --> skip
       | yes
       v
  wait (0.5 s, or what the site wants)
       |
       v
  read at most 2 MiB --> not HTML? --> it is a file, report it
       |
       v
  find links --> each one: seen? other site? too deep?
                    |                     |
                    v                     v
              page: into the line     file: event GrabFound
```

**Sequence:** window -> `start_grab` -> number -> events `GrabFound` and `GrabProgress` -> `GrabFinished` as the last one, also after an error or a stop.

**Data flow:** HTML text -> links -> clean absolute links -> `GrabFound` -> list in the window -> `add_many`.

## Source

| Part | File | Name |
|---|---|---|
| Window | `tezload/ui/grabber_dialog.py` | - |
| Walk | `tezload/grabber/crawler.py` | `Grabber` |
| HTML, links, robots | `tezload/grabber/filters.py` | `find_links`, `clean_link`, `Robots` |
| Start and stop | `tezload/core/engine.py` | `Engine.start_grab`, `stop_grab` |

## In the source

**In the source:** `Grabber._offer` in `tezload/grabber/crawler.py`.

1. Clean the address. Seen already, or too many addresses? Stop.
2. On another site, although only this site is wanted? Stop.
3. Is it a file, or one of the wanted types? Report it to the window.
4. Is it a page and not too deep? Put it on the waiting list.

This small function decides everything. `seen` prevents endless loops, because pages link to each other. A page that is too deep now may be found again on a shorter way, so it is not marked.

Redirects are treated in a special way: `_Session` stops before it follows one, so that the new address passes the same checks. Otherwise a redirect could lead the grabber to another site.

## Dependencies

`HttpSession` of the engine and `html.parser` of Python. A library such as BeautifulSoup is not needed, because only links are read.

## Failures

| Situation | Reaction |
|---|---|
| `robots.txt` forbids the page | Skipped; for the start page a text |
| `robots.txt` cannot be read | Nothing is searched. When the rules are unknown, being polite wins |
| A page fails | The others go on |
| An endless site | At most 500 pages and 100,000 addresses |

**Missing:** no login, no JavaScript, no saving of a search.

## In production

One request at a time with a pause protects the website. Reading HTML happens in a helper thread, because a large page needs CPU time.

## Build it

Find links in a text, then in one page, then add the line and `seen`, then `robots.txt`. **Common mistakes:** a recursive function (deep sites end it); forgetting relative links such as `../a.pdf`.

**Tests:** `tests/integration/test_grabber.py`, `tests/unit/test_grab_filters.py`.

---
Previous: [Many links at once](many-links.md) · [All documents](../README.md) · Next: [Categories](categories.md)
