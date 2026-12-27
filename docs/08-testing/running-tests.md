# Running tests

First do the [development setup](../01-getting-started/development-setup.md). All commands run in the project folder, in Git Bash.

## Which tests when?

```
  small change          before a pull request        before a release
       |                         |                          |
       v                         v                          v
  ruff + tests/unit  -->  all Python tests    -->  the same in Docker
   (seconds)              + Node tests             + both installers
                          (minutes)                + tests by hand
```

## Once

```bash
export PLAYWRIGHT_BROWSERS_PATH="$PWD/tools/browsers"
.venv/Scripts/python.exe -m playwright install chromium
```

The `export` line is needed in every new terminal.

## Everything

```bash
.venv/Scripts/python.exe -m ruff check .          # style and simple mistakes
.venv/Scripts/python.exe -m pytest -q -rs         # Python; -rs shows why a test was skipped
node --test tests/extension/*.mjs                 # extension
```

## One group

| Group | Command after `.venv/Scripts/python.exe -m pytest` |
|---|---|
| Unit | `tests/unit -q` |
| Integration | `tests/integration -q` |
| Windows | `tests/ui -q` |
| Videos | `tests/integration/test_media.py -q` |
| End to end | `tests/e2e -q` |
| Without long ones | `-q -m "not slow and not live"` |
| One test | `-q -k test_a6_changed_file_is_never_joined` |
| Real internet | `tests/live -q -m live` |

## End to end needs care

These tests connect Chromium to a test copy of TezLoad and remove that connection afterwards. On Windows they refuse to start when an installed TezLoad is already connected to Chromium. Remove that connection first:

```bash
MSYS_NO_PATHCONV=1 reg delete 'HKCU\Software\Chromium\NativeMessagingHosts\com.tezload.host' /f
```

Afterwards press **Repair browser connection** in the installed TezLoad.

## Ubuntu, in Docker

```bash
export MSYS_NO_PATHCONV=1        # only in Git Bash on Windows
docker build -t tezload-ubuntu -f packaging/linux/Dockerfile .
docker run --rm --init -v "$PWD:/work" tezload-ubuntu python packaging/build.py
docker run --rm --init --shm-size 512m -v "$PWD:/work" -e TEZLOAD_TOOLS=/work/build/tools tezload-ubuntu python -m pytest -q -rs
docker run --rm --init -v "$PWD:/work" tezload-ubuntu sh -c 'node --test tests/extension/*.mjs'
```

Use another copy of the project than for Windows: both write into `build`.

## Speed and endurance

```bash
.venv/Scripts/python.exe -m tests.speed
.venv/Scripts/python.exe -m tests.endurance 10      # minutes
```

## Reading the result

| Letter | Meaning | What to do |
|---|---|---|
| `.` | Passed | - |
| `F` | Failed | Read the last lines first: they show what was expected |
| `s` | Skipped | Look at the reason. It did **not** run |
| `E` | The preparation failed | Often a missing tool |

A few tests measure time. If one fails on a busy PC, run it again alone. If it fails again, it is a real problem.

## Last known results

The code of the app was tested on 2026-12-27, before this documentation was written:

| System | Python tests | Node tests |
|---|---|---|
| Windows 11 | 684 passed, 1 skipped | 84 passed |
| Ubuntu 22.04 in Docker | 688 passed, 6 skipped | 84 passed |

---
Previous: [Testing strategy](testing-strategy.md) · [All documents](../README.md) · Next: [Test cases by feature](test-cases.md)
