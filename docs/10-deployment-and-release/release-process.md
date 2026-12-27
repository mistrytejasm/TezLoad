# Release process

How a new version reaches the users. All steps are done by hand; there is no automatic release.

## Version number

`MAJOR.MINOR.PATCH`, now `0.1.0`. A leading 0 says: still young, things may change.

| Place | What |
|---|---|
| `tezload/branding.py` | `APP_VERSION`, used by app, installer and package |
| `extension/manifest.json` | Version of the extension |
| `pyproject.toml` | Version of the Python project |

## Branches

```
  feature branch --pull request--> dev --when it is stable--> main --tag--> release
```

Work begins from `dev`, and pull requests go to `dev`.

## Steps

1. Change the version in the three places.
2. Run all [tests](../08-testing/running-tests.md) on Windows and in Docker.
3. Build both packages: [Build and packaging](build-and-packaging.md).
4. Do the [manual tests](../MANUAL_TESTS.md). At least: install, first download, a video, the browser, upgrade, uninstall.
5. Write down the results in the [test report](../TEST_REPORT.md): PASS, FAIL or NOT TESTED.
6. Make a release on GitHub with both files, their SHA-256, and the known limits.
7. Download the files from the release page and compare the SHA-256 again.

## Today

| Release | File |
|---|---|
| `v0.1.0` | `TezLoad-Setup.exe` for Windows |
| `v0.1.0-ubuntu` | `.deb` for Ubuntu, marked as a pre-release (beta) |

Because the systems have separate releases, the newest entry in the list does not always have the file for your system.

## What users notice

TezLoad does not look for new versions. Users must visit the release page. The extension is not in a store, so the browser does not update it either: after an upgrade, press the round arrow on its card.

## Going back

- **Program:** install the older version again. If the newer one has changed the database, the older one refuses to open it. So copy `tezload.db` before you try a new version.
- **Video tools:** button **Go back**.

## Check list for a release

- [ ] Same version in all three places
- [ ] All tests passed on both systems, and skipped ones have a reason
- [ ] No private key in the packages (the build checks this)
- [ ] `THIRD_PARTY_NOTICES.txt` is included
- [ ] Release text names limits and what was not tested
- [ ] SHA-256 on the page is right

---
Previous: [Build and packaging](build-and-packaging.md) · [All documents](../README.md) · Next: [Technical review](../11-improvements/technical-review.md)
