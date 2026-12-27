# TezLoad

A free download manager for Windows 10 and 11, with a Chrome and Brave extension.
It is original work, with no ads, tracking or DRM bypass.

**Status: early development.** Phase 0 (setup) is done; it cannot download files yet.
See [progress](docs/PROGRESS.md) and [test results](docs/TEST_REPORT.md).

## Run from source
Needs Python 3.12 and [uv](https://docs.astral.sh/uv/).

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --group dev
.venv/Scripts/python.exe -m tezload.app
```

## Test
```bash
.venv/Scripts/python.exe -m pytest -q
```
