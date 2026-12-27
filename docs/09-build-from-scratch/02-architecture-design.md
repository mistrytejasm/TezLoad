# Step 2: Architecture design

## Objective

Decide which parts exist and who talks to whom.

## Concepts

- **Layer:** a floor of the program that uses only the floors below.
- **Thread:** a line of work. The window needs its own, or it freezes.

## Steps

**1. Draw the parts.**

```
  window.py      shows and clicks                          UI thread
     |  ^
     v  |
  service.py     the bridge between the threads
     |  ^
     v  |
  manager.py     list, queue, pause, resume                engine thread
     |     \
     v      v
  engine.py  store.py      load a file | remember the list
     |
     v
  models.py, links.py      plain data and small checks
```

**2. Give each part one sentence.** If you need the word "and" often, split it.

**3. Decide who owns the data.** The manager owns the list. The window gets copies. So two threads never change the same thing.

**4. Choose the technology.**

| Task | Choice | Why |
|---|---|---|
| Many connections | asyncio + httpx | They wait most of the time |
| Window | PySide6 | Works on Windows and Linux |
| Memory | SQLite | One file, safe at power cuts |
| Tests | pytest | Simple |

**5. Write down the states.**

```
  queued --> running --> done
    ^  \       |   \
    |   v      v    v
    +-- paused      failed --> queued
```

## Expected result

A drawing that you can explain to a friend in two minutes.

## Common mistakes

- A window that loads the file itself. It freezes.
- Drawing every detail. A plan is wrong in some places anyway; you notice it while building.

## Check list

- [ ] No arrow goes from the engine to the window, except copies of data.
- [ ] You know which thread owns the list.

**In TezLoad:** the same layers, with more parts: [System overview](../02-architecture/system-overview.md).

---
Previous: [Step 1: Requirements](01-requirements.md) · [All documents](../README.md) · Next: [Step 3: Project setup](03-project-setup.md)
