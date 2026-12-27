# Remove, export and import

**Status:** Implemented.

## Overview

Keep the list tidy, and take it to another PC.

## For the user

| Action | How |
|---|---|
| Remove selected | Del |
| Remove all that are shown | Ctrl+Shift+Del. Works with the filter, so you can remove only the finished ones |
| Also delete the files | Check box in the question. It is off at first |
| Export | File menu: a JSON file |
| Import | File menu. The downloads wait in their queue |

Deleted files do **not** go to the Recycle Bin.

## Inside

```
  export:  list --> copies --> write_list --> tezload.json
                                              no cookies, no passwords, no private ones

  import:  tezload.json --> read_list: size, form, every field --> _safe_folder --> queue
```

**Sequence:** window -> `Engine.import_list` -> helper thread reads -> each row is added -> events -> list.

**Data flow:** `Download` -> JSON with names of queue and category instead of numbers, because numbers differ between PCs.

## Source

| Part | File | Name |
|---|---|---|
| Remove | `tezload/core/manager.py` | `DownloadManager.remove` |
| Question | `tezload/ui/questions.py` | - |
| File format | `tezload/core/transfer_list.py` | `write_list`, `read_list` |
| Safety | `tezload/core/engine.py` | `Engine._safe_folder` |

## In the source

**In the source:** `Engine._safe_folder` in `tezload/core/engine.py`.

For an unfinished download from a list, it keeps the folder only if it lies inside one of your own TezLoad folders. Otherwise it takes the folder of the category.

Why so careful? Somebody could send you a "useful list" whose downloads go to the startup folder of Windows. After the next sign-in, that program would run. So an imported unfinished download may only go into folders that you have chosen in TezLoad. A path such as
`\\server\share` is refused too, because Windows would send your sign-in data to that server.

## Dependencies

`json` of Python.

## Failures

| Situation | Reaction |
|---|---|
| Not a TezLoad file, or damaged | Refused as a whole |
| Another version | "This list was made by a different version of the app" |
| Larger than 50 MB | Refused |
| Links that you already have | Skipped |
| A file is open in another program | It cannot be deleted; the entry stays |

**Missing:** queues, categories and settings are not exported. An unfinished download starts from zero on the new PC. Links in the file can hold secret keys, so do not publish it.

## Build it

Write the version number into the first file you ever export. **Common mistake:** trusting a file because your own program can write such files.

**Tests:** `test_b8_export_and_import`, `test_an_imported_list_cannot_choose_the_folder`, `test_remove_all_asks_and_can_delete_the_files`.

---
Previous: [Private windows](private-windows.md) · [All documents](../README.md) · Next: [Virus scan and safe opening](virus-scan-and-safe-opening.md)
