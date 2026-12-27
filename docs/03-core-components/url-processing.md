# URL processing

A URL, or link, is the address of something on the internet. TezLoad gets links from many places: typed text, the clipboard, a text
file, the browser, a website. None of them can be trusted, so every link goes through the same check.

## The parts of a link

```
  https://anna:secret@files.example.com:8443/music/song%201.mp3?key=abc#top
  \___/   \__________/ \_______________/ \__/ \_______________/ \_____/ \__/
  scheme  login         host             port  path               query   fragment
```

- The **login** is a secret. TezLoad takes it out at once and keeps it in memory.
- The **query** can also hold a secret key. That is why links are never written to a log.
- `%20` is a space. Links may not contain spaces, so they are written in this way.

## The pipeline

```
  typed text, clipboard, file, browser message
        |
        v
  with_scheme()      "example.com/a.zip" --> "https://example.com/a.zip"   (only typed links)
        |
        v
  check_url()        text? not too long? no spaces or hidden characters?
        |            http, https, ftp or ftps? a host? a valid port?
        |------ no --> error "unsupported_url", nothing is sent
        v
  split_login()      takes "user:password@" out of the link
        |
        v
  kind_of()          http or ftp?       (a video is chosen by the user, not by the link)
        |
        v
  probe              asks the server; follows up to 10 redirects
        |
        v
  name_from()        name from the server, else the last part of the link
        |
        v
  clean_name()       a harmless file name
        |
        v
  find_category()    the folder, by the ending of the name
```

## The check

**In the source:** `check_url` in `tezload/ipc/protocol.py`.

It returns the link unchanged, or it raises an error with a text for the user.

Step by step:

1. The value must be text, not empty, and at most 32,768 characters long.
2. Characters below 33 are spaces, line breaks and control characters. A line break inside a link could smuggle a second line into an
   HTTP request, so they are refused.
3. `urlsplit` cuts the link into its parts. Reading `parts.port` looks useless, but it makes Python check the port. `example.com:99999`
   raises a `ValueError` here.
4. Only four schemes are allowed. So `file:///etc/passwd` or `javascript:` never reach the rest of the program.

The function lies in `ipc/protocol.py`, because the native host needs it too and must not load the engine. The extension has the
same rule in JavaScript (`isGoodUrl` in `extension/lib/rules.js`), to save a useless trip. The app still checks again: a program must
never trust that somebody else has checked.

## Where the login goes

**In the source:** `split_login` in `tezload/engine/net.py`.

It looks for an `@` in the address part of the link. If there is one, the part before it becomes name and password.

The clean link goes into the database, the login into `RequestContext`, which lives only in memory. `Credentials` hides its password from
`repr`, so it cannot reach a log by accident.

## Redirects

A server may answer "look over there" (status 301, 302, 303, 307 or 308). TezLoad follows by itself instead of leaving it to the library,
because at each step it must check the new address and decide again which cookies and logins belong there. After 10 redirects it stops with
an error. The final address is saved as `final_url`.

## Which platform?

TezLoad has no list of video sites. When you press **Find video**, yt-dlp recognises the site. Links that lead to a normal page are noticed by
the file name: when the check finds an `.html` file, the window "Add link" offers to look for a video.

## Links from text

`tezload/ui/patterns.py` finds links in pasted text and expands patterns: `file[01-20].zip` gives 20 links. See
[Many links](../04-feature-guides/many-links.md).

## When it goes wrong

| Input | Result |
|---|---|
| `example.com/file.zip` typed by the user | Works, `https://` is added |
| `magnet:...`, `file:...` | "Only http, https, ftp and ftps links work." |
| Link with a space in the middle | "The link contains invalid characters." |
| Host that does not exist | The check passes, the request fails: "Could not connect to the server" |
| Link to an address inside your own network | Allowed. You may want to load from your own server. See [Security](../05-system-design/security.md) |

## Build it yourself

[Step 5 of the tutorial](../09-build-from-scratch/05-url-processing.md) builds a small version with tests. **Common mistakes:** checking a link with a
regular expression, forgetting the port, and logging the whole link.

---
Previous: [Architecture decisions](../02-architecture/architecture-decisions.md) · [All documents](../README.md) · Next: [Network and HTTP](network-and-http.md)
