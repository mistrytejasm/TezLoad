# Step 12: Packaging

## Objective

A program that people without Python can start.

## Concepts

- **Packaging:** putting Python, the libraries and your code into one folder.
- **Installer:** a program that copies this folder to the right place and makes a menu entry.

## Files

`run.py` from step 10

## Steps

**1.** Build:

```bash
.venv/Scripts/python.exe -m PyInstaller --noconfirm --windowed --name MiniDownloader run.py
```

- `--windowed`: no black console window.
- PyInstaller follows the `import` lines and collects what it finds.

**2.** Start `dist/MiniDownloader/MiniDownloader.exe`.

```
  dist/MiniDownloader/
   |-- MiniDownloader.exe     a small starter
   `-- _internal/             Python, Qt, httpx, your code
```

**3.** Give it to others: pack the whole folder `dist/MiniDownloader` as a zip file. The `.exe` alone does not work.

## Expected result

A folder of about 100 MB. The window opens without Python being installed. In our test, the program started and created its log and its list.

## Tests

1. Rename your `.venv` for a moment, and start the program again. It must still work.
2. Try it on another PC. That is the only real proof.

## Common mistakes

- Building on Windows for Ubuntu. PyInstaller builds only for the system on which it runs.
- Being surprised by "Windows protected your PC". Programs without a paid signature get this warning.
- Forgetting the licences. Qt, Python and httpx ask you to include their licence texts.

## Check list

- [ ] It starts on a PC without Python.
- [ ] The licence texts are included.

**In TezLoad:** a recipe file leaves out unneeded parts of Qt, the finished program tests itself, and Inno Setup and `dpkg-deb` make real installers: [Build and packaging](../10-deployment-and-release/build-and-packaging.md).

## You did it

You have built the core of a download manager. Compare your `engine.py` with `tezload/engine/http_task.py`: you will recognise almost everything.

---
Previous: [Step 11: Testing](11-testing.md) · [All documents](../README.md) · Next: [Build and packaging](../10-deployment-and-release/build-and-packaging.md)
