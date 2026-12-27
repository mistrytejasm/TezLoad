# Step 3: Project setup

## Objective

An empty project with its own packages that opens a small window.

## Concepts

- **Virtual environment** (`.venv`): a folder with Python packages for this project only. Other projects are not disturbed.
- **Dependency:** a package that you did not write but need.

## Files

```
  minidl-project/
   |-- pyproject.toml     name and packages
   |-- hello.py           only for this step
   |-- minidl/            the program
   |   `-- __init__.py    empty; makes the folder a package
   `-- tests/
       `-- __init__.py    empty
```

## Steps

**1.** Install [uv](https://docs.astral.sh/uv/) and make the folders:

```bash
mkdir minidl-project && cd minidl-project
mkdir minidl tests
touch minidl/__init__.py tests/__init__.py
```

**2.** Write the project file.

It is called `pyproject.toml` and holds:

| Section | Entry | Value |
|---|---|---|
| `project` | name, version | `minidl`, `0.1.0` |
| `project` | `requires-python` | 3.12 or newer |
| `project` | `dependencies` | `PySide6-Essentials` 6.8 or newer, `httpx` 0.28 or newer |
| `dependency-groups` | `dev` | `pytest`, `pytest-asyncio`, `pytest-qt`, `ruff`, `pyinstaller` |
| `tool.pytest.ini_options` | `pythonpath` | the project folder, so that tests find `minidl` |
| | `asyncio_mode` | `auto`, so that tests may be coroutines |
| | `asyncio_default_fixture_loop_scope` | `function` |
| | `qt_api` | `pyside6` |
| `tool.ruff` | `line-length` | 100 |

`dependencies` are needed to run, `dev` only to develop. The `pyproject.toml` of TezLoad shows how such a file looks.

**3.** Install:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r pyproject.toml --group dev
```

On Ubuntu, write `.venv/bin/python` instead of `.venv/Scripts/python.exe`, here and in all later steps.

**4.** A first window.

In `hello.py`, make a `QApplication`, then a `QLabel` with the text "Mini Downloader works", show it, and start the event loop with `exec`.

```bash
.venv/Scripts/python.exe hello.py
```

## Expected result

A tiny window with "Mini Downloader works". Close it, and delete `hello.py`.

## Tests

None yet. `.venv/Scripts/python.exe -m pytest --version` must print a version.

## Common mistakes

- Using the Python of the system. Always write the full path into `.venv`.
- Naming your own file `httpx.py`. Python then imports yours.

## Check list

- [ ] The window opens.
- [ ] `git init`, with `.venv/` in a file `.gitignore`.

**In TezLoad:** the same tools; see [Development setup](../01-getting-started/development-setup.md).

---
Previous: [Step 2: Architecture design](02-architecture-design.md) · [All documents](../README.md) · Next: [Step 4: Application foundation](04-application-foundation.md)
