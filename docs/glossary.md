# Glossary

Technical words in simple English.

The most important words in one picture:

```
  URL --> probe --> segments --> part file --> finished file
           |           |             |
           |           |             +-- flush: force it to the disk
           |           +-- range request: "only these bytes"
           +-- ETag: which version is it?

  window <-- events <-- engine --> database: remembers the positions
```

| Word | Meaning |
|---|---|
| **API** | The list of things that one part of a program may ask of another |
| **asyncio** | The part of Python that runs many waiting jobs on one thread |
| **Atomic** | Happens completely or not at all |
| **Backoff** | Waiting longer after each failure |
| **Backpressure** | The slow side makes the fast side wait |
| **Bit rate** | How much data a video or sound uses per second. More usually looks or sounds better |
| **Body** | The content of an HTTP answer, after the headers |
| **Branch** | A separate line of work in Git |
| **Bridge** | In TezLoad: the object that connects window and engine |
| **Bug** | A mistake in a program |
| **Certificate** | A proof that a website or program really is who it says |
| **Checksum, hash** | A short fingerprint of a file |
| **CI** | A server that runs the tests for each change |
| **Codec** | A way to make video or sound small, such as H.264 or AAC |
| **Container (file)** | A file that holds picture and sound together, such as MP4 |
| **Content script** | A part of an extension that runs inside web pages |
| **Cookie** | A small text that a website stores in the browser, often to know who you are |
| **Coroutine** | A function that can pause at `await` |
| **Database** | A program or file that stores data in an orderly way |
| **Deadlock** | Two sides wait for each other for ever |
| **Dependency** | Foreign code that a program needs |
| **Docker** | Runs a small separate Linux on your PC, useful for tests |
| **DRM** | Copy protection for films and music. TezLoad refuses it |
| **Engine** | In TezLoad: the part that downloads, without any window |
| **ETag** | A text from the server that names one version of a file |
| **Event** | A message: "this has happened" |
| **Event loop** | Decides which coroutine runs next |
| **ffmpeg** | A free program for video and sound |
| **Fixture** | A preparation for a test |
| **Flush, fsync** | Force the system to write data to the real disk |
| **Foreign key** | A column that points to a row of another table |
| **Future** | A box for an answer that comes later |
| **GIL** | A rule in Python: only one thread runs Python code at a moment |
| **Header** | Extra information before the content of an HTTP message |
| **Host, native host** | In TezLoad: the helper `tezload-host` that the browser starts. Otherwise: a computer in a network |
| **HTTP, HTTPS** | The language of the web. The S means encrypted |
| **Idempotent** | Doing it twice changes nothing more than doing it once |
| **Integration test** | Tests several parts together |
| **JSON** | Data as text: `{"name": "a.zip", "size": 10}` |
| **Layer** | A floor of a program that uses only the floors below |
| **Lock** | Only one may enter; the others wait |
| **Log** | A file in which a program writes what happened |
| **Manifest** | A file that describes an extension or a program |
| **Manifest V3** | The present rules for Chrome extensions |
| **Metadata** | Data about data, such as title and length |
| **Migration** | A numbered change of the tables of a database |
| **MIME type** | The type of a content, such as `image/png` |
| **Mock, fake** | A pretended part for a test |
| **Named pipe** | A connection between two programs on one PC (Windows) |
| **Origin** | Scheme + host + port, for example `https://example.com:443` |
| **Part, segment** | A piece of a file with its own connection |
| **Path traversal** | An attack with `../` in a name |
| **Probe** | In TezLoad: a short request to learn about a file or video |
| **Process** | A running program with its own memory |
| **Proxy** | A server between you and the internet |
| **Pull request** | "Please take my change" on GitHub |
| **Queue** | A line of things that wait |
| **Race condition** | The result depends on who is faster |
| **Range request** | "Send me only these bytes" |
| **Redirect** | The server says: "look at another address" |
| **Referrer** | The page from which you came |
| **Registry** | The place where Windows stores settings |
| **Release** | A version for users |
| **Repository** | A project with its history in Git. In the code: a class that does all database access |
| **robots.txt** | A file in which a website tells programs what they may visit |
| **Sandbox** | A program is shut in, so that it can do less harm |
| **Schema** | The plan of the tables in a database |
| **Service worker** | The background part of an extension. The browser may stop it at any time |
| **Session** | Several requests that share settings and cookies |
| **Signal (Qt)** | "This has happened", sent by an object. A **slot** is the function that reacts |
| **SmartScreen** | The Windows warning about unknown programs |
| **Snapshot** | A complete copy at one moment |
| **Sparse file** | A file with gaps that need no space |
| **SQLite** | A database in one file |
| **State machine** | Fixed states with allowed changes |
| **Stream** | Data that arrives bit by bit. Also: one picture or sound line of a video |
| **Thread** | A line of work inside a process |
| **TLS** | The encryption of HTTPS |
| **Token bucket** | A method to limit speed |
| **Transaction** | Several database changes, all or nothing |
| **Unit test** | Tests one small part |
| **Unix socket** | Like a named pipe, on Linux |
| **WAL** | A way of SQLite to write safely: first into a second file |
| **Weak ETag** | "About the same version". Begins with `W/` |
| **Widget** | A part of a window, such as a button |
| **yt-dlp** | A free program that knows how video sites work |

---
Previous: [Future roadmap](11-improvements/future-roadmap.md) · [All documents](README.md) · Next: [FAQ](faq.md)
