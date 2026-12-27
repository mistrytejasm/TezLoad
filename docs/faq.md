# FAQ

```
  Your question
     |
     +-- "Can it ...?" "Why does it ...?" ----> this page
     +-- "It does not work" ------------------> troubleshooting.md
     +-- "How do I ...?" ---------------------> 04-feature-guides
     +-- "What does this word mean?" ---------> glossary.md
```

## Using TezLoad

**Is it free?** Yes, for noncommercial use. For use in a business, ask the author. See the [licence](../LICENSE).

**Is TezLoad faster than my browser?** Only if the server limits each connection. If your line is the limit, nothing can make it faster: [measurements](05-system-design/performance.md).

**How many connections are best?** 8 is a good start. If a server refuses, use 1 or 2.

**Why does Windows warn me?** The installer has no paid signature. Compare the SHA-256 with the release page, and download it only from there.

**Does it work with YouTube?** The tool yt-dlp knows that site, but the terms of many sites forbid downloading. Download only what you are allowed to. See the [legal notes](../README.md#licence-and-legal-use).

**Can it load Netflix or other protected films?** No. TezLoad refuses copy protection, on purpose.

**Is there an app for a phone?** No. Neither Android nor iOS is supported.

**Which browsers work?** Chrome and Brave are the goal; Chromium was tested. Edge gets the connection, but was not tested. Firefox does not work.

**Does TezLoad send data about me?** No. See [PRIVACY.md](../PRIVACY.md).

**What is a `.tezpart` file?** An unfinished download. Do not delete it as long as you want to continue.

**Can I copy my list to another PC?** Yes, with File > Export. The files themselves are not included.

## For developers

**Why Python and not C++?** A download mostly waits for the network. Python is fast enough and much shorter: [decisions](02-architecture/architecture-decisions.md).

**Why no Electron?** The window needs no web page. Qt needs less memory and has fast tables.

**Why is yt-dlp a separate program and not imported?** It can be updated and stopped alone, and its errors do not end the app.

**Why does the extension not use a local web server?** Every website could try to reach it. The pipe is only for your user.

**Where do I start reading the code?** `tezload/ui/application.py`, then `core/engine.py`, `core/manager.py`, `engine/http_task.py`. The [system overview](02-architecture/system-overview.md) first.

**How do I add a language?** [Languages and themes](04-feature-guides/languages-and-themes.md#add-a-language).

**May I use the code for my own project?** For noncommercial projects, under the terms of the [licence](../LICENSE). It is not an open source licence. Do you want to learn by building? The [tutorial](09-build-from-scratch/README.md) shows the way in twelve steps, and you write every line yourself.

**Why is a test skipped?** Run `pytest -q -rs`. It shows the reason. A skipped test did not run.

---
Previous: [Glossary](glossary.md) · [All documents](README.md) · Next: [Troubleshooting](troubleshooting.md)
