# Development setup

How to run TezLoad from the source. The app is written in Python, the extension in JavaScript.

## What you need

| Program | Why |
|---|---|
| [Git](https://git-scm.com/) with Git Bash | The commands below are for Git Bash |
| [uv](https://docs.astral.sh/uv/) | Installs Python 3.12 and the packages |
| [Node.js](https://nodejs.org/) | Only for the tests of the extension |
| Docker | Only to build or test the Ubuntu package on another system |

## What you will have at the end

```
  TezLoad/
   |-- .venv/            1  Python 3.12 and the packages
   |-- build/tools/      2  yt-dlp, Deno, ffmpeg, checked
   |        |
   |        | copy
   |        v
   |-- tools/bin/        3  here the app looks for them
   |-- build/home/       4  your test data: list, settings, logs
   `-- tezload/          5  the source: python -m tezload.app
```

## Windows, step by step

```bash
git clone https://github.com/mistrytejasm/TezLoad.git
cd TezLoad

# 1. Python 3.12 and the packages, in the folder .venv
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --group dev

# 2. yt-dlp, Deno and ffmpeg. Each file is compared with a fixed SHA-256
.venv/Scripts/python.exe packaging/fetch_tools.py

# 3. The app looks for them in tools/bin when it runs from the source
mkdir -p tools/bin && cp build/tools/* tools/bin/

# 4. Your own test data, away from an installed TezLoad
export TEZLOAD_HOME="$PWD/build/home"

# 5. Start
.venv/Scripts/python.exe -m tezload.app
```

Step 3 is easy to forget. Without it, normal downloads work, but videos fail with "The video tool yt-dlp is missing".

## Connect the browser to your copy

1. In your copy, open **Tools > Connect a browser** and press **Repair browser connection**. The browser is now
   connected to this copy, not to an installed TezLoad.
2. Load the folder `extension` of the project with **Load unpacked**.
3. To go back, press **Repair browser connection** in the installed TezLoad.

From the source, the browser starts a small script (`tezload-host.bat`, on Ubuntu `tezload-host.sh`) that runs
`native_host/host.py`.

## Ubuntu

Building and testing works in Docker: see [Build and packaging](../10-deployment-and-release/build-and-packaging.md).
To start the window from the source you need a desktop and the same steps, with `.venv/bin/python` in place of
`.venv/Scripts/python.exe`. That was NOT TESTED on a real desktop.

## Before you change something

- Read [System overview](../02-architecture/system-overview.md) and
  [Directory structure](../02-architecture/directory-structure.md).
- Run the [tests](../08-testing/running-tests.md) once, so you know they pass before your change.
- Read [CONTRIBUTING.md](../../CONTRIBUTING.md).

---
Previous: [First run](first-run.md) · [All documents](../README.md) · Next: [System overview](../02-architecture/system-overview.md)
