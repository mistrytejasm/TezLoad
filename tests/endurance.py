"""A long run: 20 downloads at once and one 5 GB file, with network cuts. Watches the memory.

Run: python -m tests.endurance [minutes]
The server makes its bytes while sending, so it needs no large files. Work files go to build/.
"""

import asyncio
import ctypes
import hashlib
import multiprocessing
import random
import shutil
import sys
import time
from ctypes import wintypes
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from tezload.core.manager import DownloadManager
from tezload.core.models import Download, Status
from tezload.storage.db import open_database
from tezload.storage.repositories import DownloadStore

GB = 1024**3
MB = 1024**2
BLOCK = 256 * 1024
FOLDER = Path(__file__).resolve().parents[1] / "build" / "endurance"


def block(seed: int, number: int) -> bytes:
    """Every block differs, so bytes in a wrong place are always found."""
    return hashlib.sha256(f"{seed}:{number}".encode()).digest() * (BLOCK // 32)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    dice = random.Random(1)

    def log_message(self, *args):
        pass

    def do_GET(self):
        _, seed, size, rate = self.path.split("/")
        seed, size, rate = int(seed), int(size), int(rate)
        first, last = self.headers["Range"].removeprefix("bytes=").split("-")
        first, last = int(first), min(int(last or size), size - 1)
        self.send_response(206)
        self.send_header("Content-Length", str(last - first + 1))
        self.send_header("Content-Range", f"bytes {first}-{last}/{size}")
        self.send_header("ETag", f'"{seed}"')
        self.end_headers()
        position, began = first, time.monotonic()
        cut = first + self.dice.randrange(200 * MB) if self.dice.random() < 0.3 else None
        try:
            while position <= last:
                if cut and position > cut:  # the network "fails"
                    self.close_connection = True
                    self.connection.close()
                    return
                start = position % BLOCK
                piece = block(seed, position // BLOCK)[start : start + last - position + 1]
                self.wfile.write(piece)
                position += len(piece)
                wait = began + (position - first) / rate - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
        except OSError:
            self.close_connection = True


def serve(pipe):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    server.handle_error = lambda *args: None
    pipe.send(server.server_port)
    server.serve_forever()


class _Memory(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [
        (name, ctypes.c_size_t)
        for name in ("peak", "working", "a", "b", "c", "d", "pagefile", "peak_pagefile")
    ]


def memory_mb() -> float:
    info = _Memory(cb=ctypes.sizeof(_Memory))
    kernel = ctypes.WinDLL("kernel32")
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    ask = kernel.K32GetProcessMemoryInfo
    ask.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Memory), wintypes.DWORD]
    ask(kernel.GetCurrentProcess(), ctypes.byref(info), info.cb)
    return info.pagefile / MB


def correct(path: Path, seed: int, size: int) -> bool:
    with open(path, "rb") as file:
        for number in range(-(-size // BLOCK)):
            want = block(seed, number)[: size - number * BLOCK]
            if file.read(BLOCK) != want:
                return False
    return path.stat().st_size == size


async def run(port: int, minutes: float) -> bool:
    db = open_database(FOLDER / "endurance.db")
    manager = DownloadManager(DownloadStore(db), lambda event: None)
    seconds = minutes * 60
    small = 40 * MB
    # The small files are slow on purpose: about 30 GB in 2 hours is enough for the disk.
    seed, good, count = 0, True, 0

    async def one(size: int, rate: int, pause: bool) -> None:
        nonlocal seed, good, count
        seed += 1
        mine = seed
        url = f"http://127.0.0.1:{port}/{mine}/{size}/{rate}"
        item = Download(url, f"{mine}.bin", str(FOLDER), max_connections=4)
        await manager.add(item)
        while pause and manager.is_running(item.id):
            await asyncio.sleep(random.uniform(5, 30))
            await manager.pause(item.id)
            await manager.resume(item.id)
        status = await manager.wait(item.id)
        path = FOLDER / item.file_name
        fine = status is Status.COMPLETED and await asyncio.to_thread(correct, path, mine, size)
        good, count = good and fine, count + 1
        if not fine:
            print(f"BAD: {item.file_name} {status} {item.error_text}", flush=True)
        await manager.remove(item.id, delete_file=True)

    began = time.monotonic()
    big = asyncio.create_task(one(5 * GB, max(MB, int(5 * GB / 4 / (seconds * 0.7))), False))

    async def keep_going(number: int) -> None:
        while time.monotonic() - began < seconds * 0.9:
            await one(small, random.randrange(20_000, 100_000), number % 4 == 0)

    others = asyncio.gather(*(keep_going(n) for n in range(19)))
    readings = []
    while not (big.done() and others.done()):
        await asyncio.sleep(min(30, seconds / 20))
        readings.append(memory_mb())
        passed = time.monotonic() - began
        print(f"{passed / 60:6.1f} min  {readings[-1]:6.1f} MB  {count} files", flush=True)
    await big
    await others
    db.close()
    third = max(1, len(readings) // 3)
    early, late = max(readings[:third]), max(readings[-third:])
    print(f"{count} files, all correct: {good}. Memory: {early:.0f} MB early, {late:.0f} MB late")
    return good and late < early * 1.5 + 20


def main() -> int:
    minutes = float(sys.argv[1]) if len(sys.argv) > 1 else 120
    shutil.rmtree(FOLDER, ignore_errors=True)
    FOLDER.mkdir(parents=True)
    if shutil.disk_usage(FOLDER).free < 10 * GB:
        print("At least 10 GB of free space is needed")
        return 2
    here, there = multiprocessing.Pipe()
    server = multiprocessing.Process(target=serve, args=(there,), daemon=True)
    server.start()
    try:
        fine = asyncio.run(run(here.recv(), minutes))
    finally:
        server.terminate()
        shutil.rmtree(FOLDER, ignore_errors=True)
    print("PASS" if fine else "FAIL")
    return 0 if fine else 1


if __name__ == "__main__":
    sys.exit(main())
