# Future roadmap

**Ideas, not promises. None of these is built, and there are no dates.**

```
  now: 0.1.0          next                      later                      maybe
  +-------------+     +------------------+      +-------------------+      +-----------------+
  | Windows     |---->| ffmpeg version   |----->| signed installer  |----->| Firefox         |
  | Ubuntu beta |     | log file         |      | extension store   |      | macOS           |
  | 3 languages |     | tests on GitHub  |      | news about updates|      | more languages  |
  +-------------+     | tests by people  |      +-------------------+      +-----------------+
                      +------------------+
```

## Next: reliability

1. Items 1 to 4 of the [technical review](technical-review.md).
2. The [manual tests](../MANUAL_TESTS.md) in real Chrome, Brave and on an Ubuntu desktop.

## Later: easier for users

3. The extension in the Chrome Web Store. Then nobody needs "Developer mode". The rules of the store about videos must be read carefully first: an extension that downloads from some sites may be refused.
4. A signed installer.
5. A notice about new versions, if the user wants it.

## Maybe

6. Firefox: most of the extension could be used again.
7. Digest logins, SFTP, FTP through a proxy.
8. macOS: needs its own code for browser registration, sleep, startup and process control, and a paid developer account.

## Not planned

- Breaking copy protection, paywalls or logins.
- Tracking or ads.

## Your idea

Write an [issue](https://github.com/mistrytejasm/TezLoad/issues). Good ideas say which problem they solve.

---
Previous: [Known limitations](known-limitations.md) · [All documents](../README.md) · Next: [Glossary](../glossary.md)
