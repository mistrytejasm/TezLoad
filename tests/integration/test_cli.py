"""The command line in a real separate process. Includes A4: killing it in the middle."""

import hashlib
import os
import re
import subprocess
import sys
import time

from tezload.config import database_path
from tezload.core.models import Status
from tezload.storage.db import open_database
from tezload.storage.repositories import DownloadStore

MB = 1024 * 1024


def start(*args):
    return subprocess.Popen(
        [sys.executable, "-m", "tezload.cli", *map(str, args)],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        env=os.environ | {"PYTHONIOENCODING": "utf-8"},
    )


def run(*args):
    process = start(*args)
    output = process.communicate(timeout=60)[0].decode()
    return process.returncode, output


def saved():
    db = open_database(database_path())
    try:
        return DownloadStore(db).all()
    finally:
        db.close()


def wait_for_progress(count):
    until = time.monotonic() + 20
    while time.monotonic() < until:
        if database_path().exists():
            items = saved()
            if items and items[0].done_bytes >= count:
                return items[0].done_bytes
        time.sleep(0.05)
    raise AssertionError("no progress was saved")


def test_a4_kill_the_process_three_times(server, tmp_path):
    res = server.add("/a.bin", size=20 * MB, rate=1_000_000)
    folder = tmp_path / "out"
    process = start("add", server.url("/a.bin"), "-o", folder, "-c", 4)
    done = 0
    for _ in range(3):
        done = wait_for_progress(done + 1_500_000)
        process.kill()  # like a crash: no clean-up code runs
        process.communicate()
        assert saved()[0].status is Status.DOWNLOADING
        process = start("resume", 1)
    process.kill()
    process.communicate()
    done = saved()[0].done_bytes
    res.rate = None
    server.hits.clear()
    code, output = run("resume", 1)
    assert code == 0, output
    assert hashlib.sha256((folder / "a.bin").read_bytes()).digest() == res_hash(res)
    spans = [re.match(r"bytes=(\d+)-(\d+)", h.headers["range"]) for h in server.hits[1:]]
    first_spans = [int(m[2]) - int(m[1]) + 1 for m in spans][:4]
    assert sum(first_spans) <= 20 * MB - done + 1  # saved bytes were not asked for again


def res_hash(res):
    return hashlib.sha256(res.data).digest()


def test_everyday_use(server, tmp_path):
    server.add("/a.zip", size=100_000)
    code, output = run("add", server.url("/a.zip?token=SECRET"), "-o", tmp_path, "-n", "b.zip")
    assert code == 0 and "b.zip" in output and "SECRET" not in output
    assert (tmp_path / "b.zip").stat().st_size == 100_000
    assert "completed" in run("list")[1]
    assert run("remove", 1)[0] == 0
    assert run("list")[1].strip() == ""
    assert run("resume", 7)[0] == 1
    code, output = run("add", "file:///C:/x")
    assert code == 1 and "Traceback" not in output


def test_two_engines_cannot_run_together(server, tmp_path):
    server.add("/a.bin", size=5 * MB, rate=300_000)
    process = start("add", server.url("/a.bin"), "-o", tmp_path)
    try:
        wait_for_progress(1)
        code, output = run("resume", 1)
        assert code == 1 and "already running" in output
    finally:
        process.kill()
        process.communicate()
