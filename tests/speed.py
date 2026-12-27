"""Compares 1, 4, 8 and 16 connections. Run: python -m tests.speed

The server runs in its own process, so it does not slow the engine down.
"""

import asyncio
import multiprocessing
import random
import tempfile
import time
from pathlib import Path

from tests.server.server import TestServer
from tezload.core.manager import DownloadManager
from tezload.core.models import Download, Status
from tezload.storage.db import open_database
from tezload.storage.repositories import DownloadStore

MB = 1024 * 1024
CASES = {
    "each connection limited to 2 MB/s": ("/limited", 24 * MB, 2 * MB),
    "no server limit": ("/free", 200 * MB, None),
}


def serve(pipe):
    with TestServer() as server:
        for path, size, rate in CASES.values():
            server.add(path, random.Random(1).randbytes(size), rate=rate)
        pipe.send(server.url(""))
        pipe.recv()


async def measure(base: str, folder: Path) -> None:
    db = open_database(folder / "speed.db")
    manager = DownloadManager(DownloadStore(db), lambda event: None)
    for title, (path, size, _) in CASES.items():
        print(title)
        for connections in (1, 4, 8, 16):
            item = Download(base + path, "", str(folder), max_connections=connections)
            began = time.perf_counter()
            await manager.add(item)
            status = await manager.wait(item.id)
            took = time.perf_counter() - began
            assert status is Status.COMPLETED, item.error_text
            print(f"  {connections:>2} connections: {size / MB / took:7.1f} MB/s  ({took:.2f} s)")
            await manager.remove(item.id, delete_file=True)
    db.close()


def main() -> None:
    here, there = multiprocessing.Pipe()
    process = multiprocessing.Process(target=serve, args=(there,), daemon=True)
    process.start()
    if not here.poll(20):
        raise SystemExit("The test server did not start")
    base = here.recv()
    with tempfile.TemporaryDirectory() as folder:
        asyncio.run(measure(base, Path(folder)))
    here.send("stop")
    process.join(5)


if __name__ == "__main__":
    main()
