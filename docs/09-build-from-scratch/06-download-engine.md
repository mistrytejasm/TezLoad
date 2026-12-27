# Step 6: Download engine

## Objective

Load one file in several parts, survive errors, and never produce a damaged file. This is the longest step. Take your time.

## Concepts

- **Range request:** "give me bytes 100 to 199".
- **ETag:** the fingerprint of a version of the file.
- **Coroutine:** a function that waits at `await` while others work.
- **Backoff:** waiting longer after each failure.

## Files

`minidl/engine.py`, `try_download.py`

## The plan

```
  probe: one byte --> size? parts possible? ETag?
     |
     v
  old parts there? --> same size and ETag? --no--> stop
     |
     v
  split --> 4 coroutines, each loads its part into ONE file
     |       every second: flush the file, then store the positions
     v
  size right? --> rename "file.zip.1.part" to "file.zip"
```

## Steps

Write `minidl/engine.py` in this order.

| Name | What it is |
|---|---|
| `CONNECTIONS`, `MIN_PART`, `TRIES` | 4 connections, smallest part 256 KB, 5 tries |
| `Failed`, `Temporary` | Two error classes |
| `check_status` | Status to error |
| `probe` | Asks for one byte; returns size, "can resume", ETag |
| `split` | Size to list of parts |
| `part_path` | Path of the unfinished file: name + number + `.part` |
| `Download` | One download. It gets the item, a function `save`, and the httpx client |
| `finish` | Gives the file its real name |

### Two kinds of errors

`Temporary` means "try again", `Failed` means "stop". All later decisions become easy, because each error already says what it is. In `check_status`, 408, 429, 500, 502, 503 and 504 are temporary; everything else except 200 and 206 is a failure.

### `probe`

Send a GET request with the header `Range: bytes=0-0`. `client.stream` returns as soon as the headers have arrived. If the server answers 206, it understands ranges, and `Content-Range: bytes 0-0/2097152` tells the size after the `/`. If it answers 200, it would send everything. We leave the block, and the connection is closed.

### `split`

Number of parts = size / `MIN_PART`, but at least 1 and at most the number of connections. For 1000 bytes and 4 connections: 1000 is less than `MIN_PART`, so there is one part. For 2 MB there are four of 512 KB. The last part gets the rest of the division.

### `Download.run`

1. Call `probe`, with retries.
2. Are there saved parts, and the part file, and can the server resume? Then compare size and ETag. Not the same: `Failed`.
3. Otherwise begin fresh: store size and ETag, make the parts, create an empty part file.
4. Open the file for reading and writing, without a buffer. Load the parts, or the whole file with one connection if there are none.
5. Compare the size on the disk with the expected size.
6. Call `finish`.

If there are saved parts, size and ETag must be the same as before. Otherwise half of the old and half of the new version would end up in one file.

### `load`

It loads one part. Ask for the bytes from `pos` to `end`, with `If-Range` and the ETag (not if it begins with `W/`). The answer must be 206. For each piece: cut it, go to `pos` in the file, write, and move `pos`.

```
  part 2:   start=100          pos=150                 end=199
            |#################|..........................|
                               request: bytes=150-199
```

- `If-Range` protects the moment between `probe` and this request. If the file has changed, the server answers 200, and we stop.
- Cut off every piece that is longer than the rest of the part. Never trust a server to count correctly.
- There must be no `await` between going to the position, writing, and moving `pos`. asyncio changes to another coroutine only at an `await`, so these three steps stay together. No lock is needed.
- If the server ends too early, `Temporary` leads to a new request from the new `pos`.

### `save_now`

First `os.fsync`, then call `save` with the positions. A coroutine `save_often` calls it once a second. Think about the other order with a power cut between: the database says "150", the disk has only 120. The file would have a hole that nobody notices.

### `load_parts`

Make the file as large as the finished one. Start one task for each part, and one for `save_often`. `TaskGroup` guarantees that all four end when one fails. The saver would run for ever, so it is cancelled after the others are ready. If a task fails, pass on its own error and not the group. At the end, also after an error or a pause, call `save_now` once more.

### `again`

It gets a piece of work and tries it up to 5 times. After `Temporary` or a `TransportError` of httpx it waits 1, 2, 4, 8 seconds, multiplied with a random number between 0.5 and 1. Then it gives up with `Failed`.

### `finish`

If the name exists, try `NAME (1)`, `NAME (2)` and so on. Then rename the part file.

### `load_all`

For servers without ranges: empty the file and write everything from the beginning.

### Try it

Write a small start file `try_download.py`: it takes a link from the command line, checks it, makes an `Item` for the folder `downloads`, and runs one `Download`. Give the client the header `Accept-Encoding: identity`. At the end, print the name and the number of parts.

Start a small server in a second terminal, in a folder with some file:

```bash
.venv/Scripts/python.exe -m http.server 8000 --bind 127.0.0.1
```

```bash
.venv/Scripts/python.exe try_download.py http://127.0.0.1:8000/NAME-OF-YOUR-FILE
```

## Expected result

Your program prints 0 parts, and the file is in the folder `downloads`. Zero parts, because this simple server ignores ranges. Try a link to a file of more than 1 MB on a real website: most servers give 4 parts.

## Tests

The real tests come in [step 11](11-testing.md), with a server that can send parts and fail on purpose.

## Common mistakes

- `await client.get(url)` loads the whole file into memory.
- Opening the file for appending: it always writes at the end and ignores `seek`.
- Letting the server compress (`Accept-Encoding`): the bytes no longer fit the positions.
- Trying again after every kind of error. A mistake in your own code would be tried five times.

## Check list

- [ ] You can explain the order in `save_now`.
- [ ] You know why there is no lock.

**In TezLoad:** a free connection helps the slowest part, `Retry-After` is respected, `fsync` runs in a helper thread, cookies and proxies work: [Download engine](../03-core-components/download-engine.md). In this small version, a slow disk holds up all downloads for a moment.

---
Previous: [Step 5: URL processing](05-url-processing.md) · [All documents](../README.md) · Next: [Step 7: Download manager](07-download-manager.md)
