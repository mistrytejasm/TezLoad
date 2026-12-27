# Step 4: Application foundation

## Objective

The data of the program, its states, and a log.

## Concepts

- **Dataclass:** a class that mainly holds data. Python writes the boring code.
- **State machine:** a fixed list of states with allowed changes.
- **Log:** a file in which the program writes what happened.

## Files

`minidl/models.py`, `minidl/config.py`

## The plan

```
  Item  (one download)
  +-------------------------------------------+
  | url, folder, name, size, etag             |
  | status: queued --> running --> done       |
  | parts:                                    |
  |   Part  start=0    pos=60    end=99       |
  |         |############>.......|            |
  |   Part  start=100  pos=130   end=199      |
  |         |######>.............|            |
  +-------------------------------------------+
  done = (60 - 0) + (130 - 100) = 90 bytes
```

## Steps

**1.** The data.

In `models.py`:

| Name | Kind | Content |
|---|---|---|
| `Status` | `StrEnum` | queued, running, paused, done, failed |
| `NEXT` | Dictionary | For each state, the set of allowed next states, as in the drawing of [step 2](02-architecture-design.md) |
| `Part` | Dataclass | `start`, `end`, `pos` |
| `Item` | Dataclass | `url`, `folder`, `name`, `id`, `size` (may be unknown), `etag`, `status`, `error`, and the list `parts` |
| `Item.done` | Property | Sum of `pos - start` over all parts |
| `Item.change` | Method | Looks into `NEXT`. Not allowed: raise `RuntimeError`. Allowed: set state and error text |

Why is it built like this?

- A `Part` has three numbers. `end` is included, because HTTP counts like that. `pos` is the next byte, so `pos - start` bytes are done.
- `done` is calculated and never stored. So it can never disagree with the parts.
- `change` refuses nonsense such as from "done" to "running". A loud mistake in a test is better than a quiet one at the user's.

**2.** Folder and log.

In `config.py`, write two functions:

- `data_dir` returns the folder for list and log, and makes it if it is missing. It is the folder in the variable `MINIDL_HOME`, or else `.minidl` in the home folder.
- `start_logging` makes a `RotatingFileHandler` for `app.log` with at most 256 KB, and sets the level of the logger `httpx` to WARNING.

Notes:

- `MINIDL_HOME` lets tests use another folder.
- The log has a maximum size and starts a new file then.
- The line about httpx is easy to miss. The library writes whole links into the log, and links can hold secrets.

**3.** Try it: start Python in the project folder, make an `Item`, and change its state to running, then to done, and then to running again.

## Expected result

The first two changes work. The third gives the error "cannot go from done to running".

## Tests

They come with the parts that use the data.

## Common mistakes

- An empty list as the default value in a dataclass. All objects would share one list. Python refuses it; use `default_factory`.
- Several yes/no variables instead of one state.

## Check list

- [ ] You can explain why `end` is included.
- [ ] `models.py` imports nothing from your other files.

**In TezLoad:** `core/models.py` has more states: "probing" and "merging". The installed TezLoad has no log file of its own; here you are already better.

---
Previous: [Step 3: Project setup](03-project-setup.md) · [All documents](../README.md) · Next: [Step 5: URL processing](05-url-processing.md)
