# Build and packaging

## What is packaging?

Your friend has no Python, no PySide6 and no yt-dlp. **Packaging** puts all of it into one file. An **installer** copies it to the right place, makes a menu entry, and can remove everything again.

| | Windows | Ubuntu |
|---|---|---|
| Result | `dist/TezLoad-Setup.exe`, about 124 MB | `dist/tezload_0.1.0_amd64.deb`, about 199 MB |
| Tool | Inno Setup 6.7.4 | `dpkg-deb` |
| Admin rights | Not needed | `sudo`, as for every package |
| Build on | Windows | Ubuntu 22.04, or Docker anywhere |

There is only one kind of build. A "development build" does not exist: from the source, the app runs without a build.

## Commands

```bash
# Windows, after the development setup
.venv/Scripts/python.exe packaging/build.py

# Ubuntu package, with Docker (3 GB for the image)
export MSYS_NO_PATHCONV=1        # only in Git Bash on Windows
docker build -t tezload-ubuntu -f packaging/linux/Dockerfile .
docker run --rm --init -v "$PWD:/work" tezload-ubuntu python packaging/build.py
```

Use two copies of the project for the two systems, because both write into `build`. After Docker on Linux, the files belong to `root`; `sudo chown -R "$USER" build dist tools` takes them back.

`--app-only` stops after `build/app/TezLoad`, which already runs.

## What happens

```
  packaging/build.py
     |
     1  fetch_tools.prepare()    yt-dlp, Deno, ffmpeg: exact version, size and SHA-256 --> build/tools
     2  notices.write()          licence texts --> THIRD_PARTY_NOTICES.txt
     3  copy_extension()         only the files that a browser needs
     4  build_app()              PyInstaller with tezload.spec --> build/app/TezLoad
     5  refuse_private_files()   a private key inside? --> stop
     6  check_app()              start both programs and look at the answers
     7  Windows: Inno Setup      Ubuntu: linux/deb.py
     |
     v
  dist/    name, size and SHA-256 are printed
```

**Step 1, why fixed versions?** The same source must give the same program next month. A file with another checksum is refused.

**Step 4.** PyInstaller follows the `import` lines. Parts that are loaded later must be named, so the recipe names all modules of `tezload`. App and host share one folder `_internal`, which saves space. "onedir" (a folder) is used and
not "onefile", because a single file must unpack itself at every start.

**Step 6** is unusual and useful: the finished program is started and must load every part of itself. The host must start, answer "app_not_running" and end. An error here is found before anybody downloads it.

**In the source:** `refuse_private_files` in `packaging/build.py`.

It looks into every file below 1 MB for the first line of a private key and stops the build if it finds one.

The key of the extension must never be published. Whoever has it could make another extension with the same ID.

## Making it small

`packaging/bundle_rules.py` leaves out what Qt brings but TezLoad does not use, such as QML and PDF. `tests/unit/test_packaging.py` checks these rules.

## The Windows installer

`packaging/tezload.iss` is the recipe for Inno Setup.

1. Program to `%LOCALAPPDATA%\Programs\TezLoad`, for this user only.
2. Tools to `%LOCALAPPDATA%\TezLoad\tools`.
3. Registry: where the browsers find the host. Only under `HKEY_CURRENT_USER`.
4. Entries in the Start menu, and on the desktop if wanted.

During an **upgrade**, TezLoad is asked to close, and the browser must not start the old host while files are replaced. So the small file that names the host is renamed for that time.

**Uninstalling** removes program, tools and registry entries, and asks about your settings. The answer "No" is the default.

## The Ubuntu package

`packaging/linux/deb.py` puts everything under `/opt/tezload`, with a link in `/usr/bin`, a menu entry and icons. `dpkg-shlibdeps` finds out which system libraries are needed, so `apt` installs them too. Before the removal, a small script closes TezLoad.

The package is built on Ubuntu 22.04, the oldest supported version. Programs usually run on newer systems, but not on older ones.

## Signing

Not implemented. The Windows installer has no signature, so SmartScreen warns. A certificate costs money every year.

## Problems

| Message | Reason |
|---|---|
| A tool "differs" or cannot be loaded | The page has removed the file. The fixed ffmpeg build will be deleted around 2027-01-09: see the [review](../11-improvements/technical-review.md) |
| `packaging/build.py` does not exist (Docker) | `MSYS_NO_PATHCONV=1` is missing in Git Bash |
| Access denied in `build/app` | The built TezLoad still runs |

---
Previous: [Step 12: Packaging](../09-build-from-scratch/12-packaging.md) · [All documents](../README.md) · Next: [Release process](release-process.md)
