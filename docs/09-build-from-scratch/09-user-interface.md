# Step 9: User interface

## Objective

A window with a field, a table and three buttons.

## Concepts

- **Widget:** a building block such as a button.
- **Layout:** it arranges widgets, also when the window changes its size.
- **Signal and slot:** "when this happens, call that".

## Files

`minidl/window.py`

## The plan

```
  +--------------------------------------------------+
  | [ https://example.com/file.zip          ] [ Add ]|
  | (message)                                        |
  | +-----------+----------------------+-----------+ |
  | | Name      | Progress             | Status    | |
  | | data.bin  | ########......  55%  | running   | |
  | +-----------+----------------------+-----------+ |
  | [ Pause ]        [ Resume ]         [ Remove ]   |
  +--------------------------------------------------+
```

## Steps

Write a class `Window`, a kind of `QWidget`. It gets the service and the folder for the files.

| Part | What it does |
|---|---|
| Signals `told` and `listed` | Carry news and the first list. Connect both as `QueuedConnection` |
| `load` | Asks for the first list. When the answer is there, it sends `listed` |
| `show_all` | Calls `show_item` for each item |
| `add` | Checks the link. Bad: show the text. Good: empty the field and call "add" of the service |
| `do` | Calls "pause", "resume" or "remove" for each selected row |
| `show_item` | Gets an item: make a row if it is new, then update name, bar and state. Gets a number: remove that row |

Explanations:

- **The window knows nothing about HTTP.** It calls the service with a name, and shows what it gets.
- **`told`** is a signal. The engine thread sends it, and Qt delivers it on the thread of the window. This is the most important line of the file. Touching a widget from another thread leads to crashes that come only sometimes.
- **A trap with three buttons in one loop:** a small function made in a loop looks up its variable only at the click. Then all three buttons would do the last thing, "remove". Give each function its own copy, as a default value.
- **A list of numbers** connects the row with the number of the download.
- The link is checked at once, so a mistake is shown without asking the engine.

## Expected result

Nothing to see yet: the window needs the service of the next step. But importing `minidl.window` in Python must work without an error.

## Tests

`tests/test_window.py` in step 11.

## Common mistakes

- `time.sleep` or a network request in a slot. The window freezes.
- Reading the state of a download from the text in the table. The table only shows; the truth is in the manager.

## Check list

- [ ] You can explain on which thread `show_item` runs.
- [ ] The window has no word of HTTP or SQL.

**In TezLoad:** a model/view table for thousands of rows, collected changes, three languages, keyboard and screen reader support: [User interface](../03-core-components/user-interface.md).

---
Previous: [Step 8: Persistence](08-persistence.md) · [All documents](../README.md) · Next: [Step 10: Integration](10-integration.md)
