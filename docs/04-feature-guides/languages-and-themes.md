# Languages and themes

**Status:** Implemented: English, Hindi, Gujarati; light, dark, or like the system. The extension is only in English. Hindi and Gujarati were not checked by a native speaker.

## Overview

You can change the language and the colours while TezLoad runs, without a restart.

## For the user

Settings > General: **Language** and **Theme**.

## Inside

```
  tr("add.now")
     |
     v
  on Ubuntu: is there "add.now_linux"? --> use that
     |
     v
  table of the language --> missing? --> English --> missing? --> the key itself
```

```
  settings saved --> language: every window calls retranslate()
                 `-> theme:    new palette + style sheet --> icons are drawn again
```

**Sequence:** `Engine.save_settings` -> event `ListsChanged` -> `Controller` -> windows.

**Data flow:** `translations/en.json`, `hi.json`, `gu.json` -> `tr()` -> labels.

## Source

| Part | File | Name |
|---|---|---|
| Texts | `tezload/ui/i18n.py` | `tr`, `tr_error` |
| Colours | `tezload/ui/theme.py` | `Colors`, `apply`, `style_sheet` |
| Icons | `tezload/ui/art.py` | - |
| Live change | `tezload/ui/widgets.py` | `Bindings` |

## In the source

**In the source:** `tr_error` in `tezload/ui/i18n.py`.

It looks for the exact text in the list of the language, then for a pattern that fits. If nothing is found, the English text is shown.

The engine does not know languages. It sends an English text and a code. The window looks for the translation. Texts with a changing part, such as "error 503", are stored as a pattern: "error {status}".

## Dependencies

None. Qt has its own system for translations, but JSON files are easier for contributors.

## Failures

| Situation | Reaction |
|---|---|
| A translation is missing | English |
| Unknown language in the settings | English |

**Missing:** plural forms ("1 file", "2 files") and languages written from right to left.

## Add a language

1. Copy `tezload/ui/translations/en.json` to a file with the new code, and translate the values, not the keys.
2. Add the code to `LANGUAGES` in `i18n.py`.
3. Run `tests/ui/test_i18n.py`. It compares all keys and all placeholders such as `{count}`.

**Common mistake:** joining sentences from pieces. The order of words differs between languages.

**Tests:** `tests/ui/test_i18n.py`, `test_languages_and_themes_change_while_running`.

---
Previous: [Tray, copied links and start with the PC](tray-clipboard-and-startup.md) · [All documents](../README.md) · Next: [Command line](command-line.md)
