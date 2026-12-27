# Networking and HTTP explained

For everyone who has never looked behind a link.

## From the link to the file

```
  https://files.example.com/a.zip
        |
        v
  1. DNS         "files.example.com" --> 203.0.113.7          the phone book
        |
        v
  2. TCP         a reliable line to port 443                  the call
        |
        v
  3. TLS         check who it is, encrypt                     the secret language
        |
        v
  4. HTTP        "GET /a.zip"  --> "200 OK" + bytes           the conversation
```

The system does steps 1 and 2, `ssl` of Python step 3, httpx step 4.

## A request and its answer

```
  GET /a.zip HTTP/1.1                     <-- method, path, version
  Host: files.example.com                 <-- headers
  Range: bytes=0-0
                                          <-- empty line: end of the headers

  HTTP/1.1 206 Partial Content            <-- status
  Content-Range: bytes 0-0/104857600
  Content-Length: 1
  ETag: "5f3c-a81"

  P                                       <-- the body, here one byte
```

## Status codes

| Code | Meaning | TezLoad |
|---|---|---|
| 200 | OK, the whole file | Load from the start |
| 206 | OK, only a part | Parts are possible |
| 301, 302, 303, 307, 308 | It is somewhere else | Follow, at most 10 times |
| 401, 407 | Login needed (site, proxy) | Ask for the login |
| 403, 404, 410 | Forbidden, not there, gone | Perhaps an expired link |
| 416 | This range does not exist | Has the file changed? |
| 429, 503 | Too many requests, busy | Wait, as long as `Retry-After` says |
| 500 | Error in the server | Try again |

## Range requests

`Range: bytes=1000-1999` asks for 1000 bytes, from number 1000 to 1999. **Both ends are included**, and counting starts at 0. This is the most common source of mistakes by one.

Without range requests there is no resume and there are no parts. A server does not have to support them. It then answers 200 and sends everything.

## Why do parts make a download faster?

```
  the server gives 2 MB/s to each connection, the line can do 16 MB/s

  1 connection    ==                    2 MB/s
  8 connections   ================     16 MB/s
```

If the line itself is the limit, more connections do not help: see [Performance](performance.md). Too many connections can annoy a server. TezLoad uses 8 at first and at most 32.

## HTTP/1.1, HTTP/2, HTTP/3

With HTTP/1.1, each request needs its own connection at that moment. HTTP/2 puts many requests on one connection. For web pages that is better, but for parts it would remove the advantage. TezLoad uses only HTTP/1.1.

## Caching

- **What:** keeping an answer to use it again.
- **In TezLoad:** the list of qualities of a video is kept for 25 minutes in the extension; texts and icons are loaded once. Files are not cached.
- **Trade-off:** a cache can be old. That is why "Try again" asks freshly.
- **When not:** for the question "has the file changed?". There an old answer would be dangerous.

## Rate limiting

- **From the server:** "not more than N requests". TezLoad obeys `Retry-After` and uses fewer connections.
- **From us:** the grabber waits 0.5 seconds between pages, or as long as `robots.txt` asks.
- **Of the user:** the token bucket of the [speed limit](../04-feature-guides/speed-limit-and-network-speed.md).

## Try it yourself

```bash
# Ask for one byte and show only the headers
curl -s -D - -o /dev/null -r 0-0 https://example.com/
```

Look for `206`, `Content-Range` and `ETag`. If you see `200`, this server cannot send parts of this page.

**Where in the code:** [Network and HTTP](../03-core-components/network-and-http.md).

---
Previous: [Queues, state machines and idempotency](queues-and-state-machines.md) · [All documents](../README.md) · Next: [Reliability and recovery](reliability-and-recovery.md)
