# Step 8: Persistence

## Objective

The list is still there after a restart.

## Concepts

- **SQLite:** a database in one file. Python has it built in.
- **Transaction:** a change that happens completely or not at all.
- **Migration:** a numbered change of the tables, for later versions.

## Files

`minidl/store.py` (replaces the one of step 7)

## Steps

**1.** The table.

```
  items
  +----+-----+--------+----------+---------+------+--------+-------+---------------------+
  | id | url | folder | name     | size    | etag | status | error | parts               |
  +----+-----+--------+----------+---------+------+--------+-------+---------------------+
  | 1  | ... | ...    | data.bin | 2097152 | "x"  | paused |       | [[0, 524287, 9000], |
  |    |     |        |          |         |      |        |       |  ...]               |
  +----+-----+--------+----------+---------+------+--------+-------+---------------------+
```

The parts are stored as JSON text in one column. We never search in them, so a second table is not needed.

**2.** The code. The methods have the same names as before, so `manager.py` does not change.

| Part | What it does |
|---|---|
| `MIGRATIONS` | A list of SQL texts. The first one creates the table |
| `COLUMNS` | The names of the columns, except `id` and `parts` |
| Opening | Connect, switch on WAL and `synchronous = FULL`, read `user_version`, run the missing migrations, and store the new number after each |
| `add` | Insert a row and write its new number into the item |
| `save` | Update the row with this number |
| `remove` | Delete the row |
| `all` | Read all rows in the order of their numbers, and make items, states and parts of them |

- **`user_version`** is a number that SQLite keeps for you. It says how many migrations have run. If you need a new column later, add a second entry to `MIGRATIONS`. Never change the first.
- **Placeholders** (`?`) keep values out of the command. The name `'); DROP TABLE items; --` is then only a strange name.
- Only the names of columns, which stand in your own program, may be put into the SQL text directly.
- **`synchronous = FULL`** waits until the disk really has the data.

**3.** Try it: start Python, open a store with the file `try.db`, add an item, and print `all`. Do it again, then delete `try.db`.

## Expected result

The second time, two items are there, with the numbers 1 and 2.

## Tests

`test_restart_of_the_app` in step 11 closes everything in the middle of a download and continues.

## Common mistakes

- Using the connection in another thread. SQLite in Python refuses that. Here it is made on the engine thread and stays there.
- Saving after every small piece of data. Once a second is enough.

## Check list

- [ ] You can say what happens at a crash between two saves.
- [ ] You know how to add a column.

**In TezLoad:** five tables, and the segments have their own: [Persistence](../03-core-components/persistence.md).

---
Previous: [Step 7: Download manager](07-download-manager.md) · [All documents](../README.md) · Next: [Step 9: User interface](09-user-interface.md)
