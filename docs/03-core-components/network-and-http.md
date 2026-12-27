# Network and HTTP

`tezload/engine/net.py` makes one HTTP request in a safe and predictable way. Everything that speaks HTTP uses it: downloads, the
grabber and the tool updates. New to HTTP? Read [Networking and HTTP explained](../05-system-design/networking-and-http.md) first.

## One request

```
  caller: async with session.get(url, Range="bytes=0-0") as reply:
        |
        v
  +--> is it http or https with a host?         no --> DownloadError
  |     |
  |     v
  |   build the headers for THIS address
  |     |-- User-Agent (of the browser, or "TezLoad/0.1.0")
  |     |-- Cookie         only cookies that belong to this site
  |     |-- Referer        the full page only for the same site
  |     `-- Authorization  only for the exact first server
  |     |
  |     v
  |   send, read only the headers of the answer
  |     |
  |     v
  |   remember new cookies
  |     |
  `-- redirect? (at most 10)
        | no
        v
  check_status()     Temporary, LinkRefused, DownloadError, or fine
        |
        v
  the caller reads the body piece by piece
```

**In the source:** `HttpSession.get` in `tezload/engine/net.py`.

1. Check that the address is a web address.
2. Send the request with the right headers for this address, and learn new cookies.
3. Is the answer a redirect? Go to the new address and begin again, at most 10 times.
4. Check the status, and give the answer to the caller.

Some details:

- `@asynccontextmanager` turns the function into something for `async with`. The connection is closed when the block ends, also after an error.
- `self.client.stream` returns as soon as the headers are there. The body, perhaps 4 GB, is not loaded into memory.
- `extra` arrives as `If_Range`, because Python names cannot contain `-`. The function changes `_` to `-`.
- At the end, it turns all errors of the library into our own. Their texts never contain the link.

## Headers

| Header | Why |
|---|---|
| `Accept-Encoding: identity` | "Send the plain bytes." Compressed data would not fit the byte positions |
| `Range: bytes=100-199` | Ask only for this part |
| `If-Range: "etag"` | "Only if the file is still the same, else send all of it" |
| `Cookie`, `Authorization` | Prove who you are, when the user gave these |

## Cookies and logins

The extension may hand over cookies of the site. A cookie is like a key, so it must never reach another site, not even after a
redirect. The class `_Cookies` uses the cookie rules of the Python standard library with strict settings. httpx has its own cookie jar,
which is switched off here.

| Rule | Example |
|---|---|
| A cookie for exactly one host stays there | One of `example.com` is not sent to `cdn.example.com` |
| A cookie of a whole domain goes to its hosts | One of `.example.com` goes to `cdn.example.com` |
| A "secure" cookie needs https | It is never sent over http |
| A login belongs to one origin | One for `https://a.com:443` is not sent to `http://a.com` |

Only HTTP Basic logins are supported. Digest logins are not implemented.

## Proxy

A proxy is a server in between, for example in a company. Without a setting, the proxy of the system is used. The user can also choose an
`http`, `https`, `socks5` or `socks5h` proxy. Its password is kept in the password store and not in the database.

## Timeouts

| What | Limit |
|---|---|
| Making a connection | 15 seconds |
| Silence while reading | 30 seconds |
| A whole download | No limit |

There is no limit for the whole, because a large file on a slow line may really need a day. Silence is the sign of a problem, not a long time.

## Which answer means what

**In the source:** `check_status` in `tezload/engine/net.py`.

It lets 200, 206 and 416 pass. Every other status becomes one of these errors:

| Class | Meaning | Reaction |
|---|---|---|
| `Temporary` | The server is busy or the line broke | Wait and try again |
| `LinkRefused` | 401, 403, 404, 410 | Perhaps the link has expired |
| `DownloadError` | Trying again does not help | Stop and tell the user |

## Certificates

HTTPS needs proof that the server is who it says. TezLoad always checks this (`tls_context`), with the public list of certifi and the certificates of
the system. There is no switch to turn it off. For FTPS the same check is used.

## Rate limits

- **The server's limit:** 429 and 503 with `Retry-After` are respected. If several connections run, the extra ones stop. If the server asks for more
  than 10 minutes, the download fails with a clear text.
- **The user's limit:** see [Speed limit](../04-feature-guides/speed-limit-and-network-speed.md).

## Limits and ideas

- HTTP/2 and HTTP/3 are not used. For parts this is wanted: with HTTP/2 all parts would share one connection.
- Every download has its own session. A shared one would save some handshakes for many small files.

**Source:** `tezload/engine/net.py`. **Tests:** `tests/unit/test_net.py`, `tests/integration/test_http.py`.

---
Previous: [URL processing](url-processing.md) · [All documents](../README.md) · Next: [Download engine](download-engine.md)
