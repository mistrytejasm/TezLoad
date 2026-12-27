# TezLoad

A free download manager for Windows 10 and 11, with a Chrome and Brave extension.
It is original work, with no ads, tracking or DRM bypass.

**Status: early development.** The download engine works from the command line. The window cannot
download files yet.
See [progress](docs/PROGRESS.md) and [test results](docs/TEST_REPORT.md).

## Run from source
Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --group dev
.venv/Scripts/python.exe -m tezload.app
```

## Command line
```bash
.venv/Scripts/python.exe -m tezload.cli add <link>        # Ctrl+C pauses
.venv/Scripts/python.exe -m tezload.cli list
.venv/Scripts/python.exe -m tezload.cli resume <number>
.venv/Scripts/python.exe -m tezload.cli --help
```
Files go to `Downloads\TezLoad` unless you give a folder with `-o`.

## Test
```bash
.venv/Scripts/python.exe -m pytest -q
```
