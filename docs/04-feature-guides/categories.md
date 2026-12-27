# Categories

**Status:** Implemented.

## Overview

Files are sorted into folders by their type: a PDF into `Documents`, a song into `Music`.

## For the user

Open **Categories** from the menu. Each category has a name, file types and a folder. The folder can be a name such as `Music` inside your download folder, or a full path such as `E:\Films`. The five first ones are Compressed, Documents, Music, Video
and Programs. A click on a category at the left shows only its files.

## Inside

```
  file name "report.PDF"
       |
       v
  ending "pdf" in a category? -- yes --> Documents
       | no
       v
  type from the server (MIME), e.g. "audio/mpeg" --> ending "mp3" --> Music
       | nothing
       v
  no category: the download folder itself
```

**Sequence:** check of the link -> `Engine.describe` -> `find_category` -> `folder_of` -> suggestion in the window. The user's own choice always wins.

**Data flow:** table `categories` -> `Category` objects -> `category_id` and `save_dir` of the download.

## Source

| Part | File | Name |
|---|---|---|
| Rules | `tezload/core/categories.py` | `find_category`, `folder_of`, `DEFAULTS` |
| Saving | `tezload/core/engine.py` | `Engine.save_category`, `delete_category` |
| Database | `tezload/storage/organising.py` | `CategoryStore` |
| Window | `tezload/ui/categories_dialog.py` | - |

## In the source

**In the source:** `find_category` in `tezload/core/categories.py`.

It compares the ending of the name with the endings of all categories. Only if nothing fits, it uses the MIME type.

The ending is asked first, because many servers send the useless type `application/octet-stream`.

**In the source:** `folder_of` in `tezload/core/categories.py`.

It joins the download folder and the folder of the category.

A nice trick of `Path`: if `category.folder` is a full path, `/` ignores the first part. So the same step covers both cases.

## Dependencies

`mimetypes` and `pathlib` of Python.

## Failures

| Situation | Reaction |
|---|---|
| Two categories with the same name | Refused |
| One type in two categories | The first one wins |
| A folder with `..` | Refused in the window |
| Deleting a category | The downloads stay, without a category. No file is touched |

**Missing:** changing a category does not move files that are already finished. Rules by website do not exist.

## Build it

A dictionary from ending to folder is enough for the start. **Common mistake:** comparing `PDF` with `pdf` without lower case.

**Tests:** `test_b1_categories`, `test_b1_files_go_to_their_folders`, `test_b1_own_categories`.

---
Previous: [Website grabber](website-grabber.md) · [All documents](../README.md) · Next: [Refresh an expired link](refresh-an-expired-link.md)
