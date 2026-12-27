"""Risky cases for the engine: odd servers, damaged part files and badly timed commands."""

import asyncio
import errno
import gzip
import hashlib
import re
import threading
import time
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from tests.server.server import make_data
from tezload.core import events as ev
from tezload.core.models import ErrorCode, Status
from tezload.engine import files
from tezload.engine.errors import FileChanged

KB, MB = 1024, 1024 * 1024


@contextmanager
def odd_server(answer):
    """A server for replies that the shared one cannot make. `answer(request, start, end)` gets
    the numbers of the Range header (None without one). Yields (url, list of Range headers)."""
    asked = []

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *args):
            pass

        def do_GET(self):
            wanted = self.headers.get("Range")
            asked.append(wanted)
            found = re.fullmatch(r"bytes=(\d+)-(\d+)", wanted or "")
            try:
                answer(self, *(map(int, found.groups()) if found else (None, None)))
            except ConnectionError:
                self.close_connection = True

    class Server(ThreadingHTTPServer):
        daemon_threads = True

        def handle_error(self, request, client_address):
            pass

    http = Server(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=http.serve_forever, args=(0.02,), daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{http.server_port}/file.bin", asked
    finally:
        http.shutdown()
        http.server_close()
        thread.join(5)


def reply(request, status, headers, body=b""):
    request.send_response(status)
    for name, value in headers.items():
        request.send_header(name, value)
    request.end_headers()
    request.wfile.write(body)


def send_chunked(request, data, finish=True):
    request.send_response(200)
    request.send_header("Transfer-Encoding", "chunked")
    request.end_headers()
    for at in range(0, len(data), 50_000):
        piece = data[at : at + 50_000]
        request.wfile.write(b"%x\r\n%b\r\n" % (len(piece), piece))
    if finish:
        request.wfile.write(b"0\r\n\r\n")
    else:
        request.close_connection = True


async def finish(rig, item, seconds=10):
    async with asyncio.timeout(seconds):
        return await rig.manager.wait(item.id)


async def paused_halfway(rig, server, count=300_000, **options):
    """A 2 MB download that was paused after at least `count` bytes. The server is fast again."""
    res = server.add("/a.bin", size=2 * MB, rate=500_000, **options)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, count)
    await rig.manager.pause(item.id)
    assert item.status is Status.PAUSED
    res.rate = None
    server.hits.clear()
    return res, item


def first_bytes_asked(server):
    """Where each request began, without the 1-byte probes."""
    asked = [h.headers.get("range", "") for h in server.hits]
    return [int(r[6:].split("-")[0]) for r in asked if r and r != "bytes=0-0"]


# ---- lengths and encodings ----


async def test_too_long_content_length_is_never_a_finished_file(rig, server):
    server.add("/a.bin", size=200_000, ranges=False, extra_length=100)
    item = await rig.add(server.url("/a.bin"))
    await finish(rig, item)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.NETWORK)
    assert not rig.path(item).exists()
    server.resources["/a.bin"].extra_length = 0
    await rig.manager.resume(item.id)
    await finish(rig, item)
    rig.check(item, server.resources["/a.bin"].data)


async def test_chunked_reply_without_a_length(rig):
    data = make_data(700_000)
    turns = iter([True, False])  # the probe is complete, then one reply breaks off

    def answer(request, start, end):
        send_chunked(request, data, next(turns, True))

    with odd_server(answer) as (url, asked):
        item = await rig.add(url)
        await finish(rig, item)
        rig.check(item, data)
        assert len(asked) == 3
    assert rig.has(ev.ResumeUnavailable)


@pytest.mark.parametrize("ranges", [True, False])
async def test_unwanted_gzip_is_unpacked(rig, ranges):
    data = make_data(100_000) + bytes(400_000)
    packed = gzip.compress(data)

    def answer(request, start, end):
        headers = {"Content-Encoding": "gzip", "ETag": '"z"'}
        if ranges and start is not None:
            part = packed[start : end + 1]
            headers["Content-Range"] = f"bytes {start}-{end}/{len(packed)}"
            reply(request, 206, headers | {"Content-Length": len(part)}, part)
        else:
            reply(request, 200, headers | {"Content-Length": len(packed)}, packed)

    with odd_server(answer) as (url, _):
        item = await rig.add(url)
        await finish(rig, item)
        rig.check(item, data)


# ---- ranges and validators ----


async def test_parts_without_etag_are_accepted(rig):
    data = make_data(600_000)

    def answer(request, start, end):
        headers = {"Content-Range": f"bytes {start}-{end}/{len(data)}"}
        if (start, end) == (0, 0):
            headers["ETag"] = '"only-in-the-probe"'
        part = data[start : end + 1]
        reply(request, 206, headers | {"Content-Length": len(part)}, part)

    with odd_server(answer) as (url, _):
        item = await rig.add(url, max_connections=4)
        await finish(rig, item)
        rig.check(item, data)


async def test_server_that_sends_less_than_asked(rig):
    data = make_data(500_000)

    def answer(request, start, end):
        end = min(end, start + 40_000 - 1)
        part = data[start : end + 1]
        headers = {"Content-Range": f"bytes {start}-{end}/{len(data)}", "ETag": '"v1"'}
        reply(request, 206, headers | {"Content-Length": len(part)}, part)

    with odd_server(answer) as (url, _):
        item = await rig.add(url, max_connections=3)
        await finish(rig, item)
        rig.check(item, data)


async def test_wrong_part_is_never_written(rig):
    data = make_data(300_000)

    def answer(request, start, end):
        shift = 0 if (start, end) == (0, 0) else 1
        part = data[start + shift : end + 1]
        headers = {"Content-Range": f"bytes {start + shift}-{end}/{len(data)}", "ETag": '"v1"'}
        reply(request, 206, headers | {"Content-Length": len(part)}, part)

    with odd_server(answer) as (url, _):
        item = await rig.add(url, max_connections=2)
        await finish(rig, item)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.NETWORK)
    assert item.done_bytes == 0


async def test_ranges_switched_off_while_running(rig, server):
    res = server.add("/a.bin", size=2 * MB, rate=500_000)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    res.ranges = False
    server.stopping.set()  # break the open connections
    await asyncio.sleep(0.3)
    server.stopping.clear()
    await finish(rig, item)
    assert item.status is Status.FAILED
    assert not rig.path(item).exists()
    res.rate = None
    await rig.manager.resume(item.id)
    await finish(rig, item)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.UNSUPPORTED)
    await rig.manager.restart(item.id)
    await finish(rig, item)
    rig.check(item, res.data)


async def test_etag_lost_on_resume_asks_the_user(rig, server):
    res, item = await paused_halfway(rig, server)
    res.etag = None
    await rig.manager.resume(item.id)
    await finish(rig, item)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.FILE_CHANGED)
    assert rig.has(ev.FileChangedOnServer)
    await rig.manager.restart(item.id)
    await finish(rig, item)
    rig.check(item, res.data)


# ---- redirects ----


async def test_redirect_loop_stops(rig, server):
    server.add("/a", redirect="/b")
    server.add("/b", redirect="/a")
    item = await rig.add(server.url("/a"))
    await finish(rig, item)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.HTTP_STATUS)
    assert len(server.hits) <= 12


@pytest.mark.parametrize(
    "target",
    ["ftp://127.0.0.1/a.bin", "file:///C:/Windows/win.ini", "http://["],
)
async def test_redirect_to_a_bad_address(rig, server, target):
    server.add("/a", redirect=target)
    item = await rig.add(server.url("/a"))
    await finish(rig, item)
    assert item.status is Status.FAILED
    assert item.error_code is not ErrorCode.INTERNAL
    assert not list(rig.folder.glob("*"))


async def test_redirect_to_an_impossible_port(rig, server):
    """Port 65536 + n does not exist. It must not quietly become port n."""
    server.add("/secret", size=1000)
    port = int(server.url("").rsplit(":", 1)[1])
    server.add("/a", redirect=f"http://127.0.0.1:{port + 65536}/secret")
    item = await rig.add(server.url("/a"))
    await finish(rig, item)
    assert {h.path for h in server.hits} == {"/a"}
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.UNSUPPORTED)


# ---- the part file ----


@pytest.mark.parametrize("damage", ["deleted", "shortened", "emptied", "folder"])
async def test_damaged_part_file_starts_again(rig, server, damage):
    res, item = await paused_halfway(rig, server)
    part = Path(item.temp_path)
    if damage == "shortened":
        with open(part, "r+b") as file:
            file.truncate(MB)
    elif damage == "emptied":
        part.write_bytes(b"")
    else:
        part.unlink()
        if damage == "folder":
            rig.folder.rmdir()
    await rig.manager.resume(item.id)
    await finish(rig, item)
    rig.check(item, res.data)
    assert item.file_name == "a.bin"


@pytest.mark.parametrize(
    "number, code", [(errno.EIO, ErrorCode.DISK_ERROR), (errno.ENOSPC, ErrorCode.DISK_FULL)]
)
async def test_write_error_stops_and_can_be_continued(rig, server, monkeypatch, number, code):
    res = server.add("/a.bin", size=2 * MB)
    real = files.PartFile.write_at
    left = [10]

    def failing(self, position, data):
        left[0] -= 1
        if left[0] < 0:
            raise files.disk_error(OSError(number, "test"))
        real(self, position, data)

    monkeypatch.setattr(files.PartFile, "write_at", failing)
    item = await rig.add(server.url("/a.bin"), max_connections=4)
    await finish(rig, item)
    assert (item.status, item.error_code) == (Status.FAILED, code)
    assert 0 < item.done_bytes < 2 * MB
    monkeypatch.setattr(files.PartFile, "write_at", real)
    server.hits.clear()
    await rig.manager.resume(item.id)
    await finish(rig, item)
    rig.check(item, res.data)
    assert 0 not in first_bytes_asked(server)  # it continued


async def test_two_downloads_with_the_same_name(rig, server):
    one = server.add("/1/a.bin", size=MB, rate=2 * MB)
    two = server.add("/2/a.bin", size=MB, seed=7, rate=2 * MB)
    first = await rig.add(server.url("/1/a.bin"), max_connections=2)
    second = await rig.add(server.url("/2/a.bin"), max_connections=2)
    await finish(rig, first)
    await finish(rig, second)
    rig.check(first, one.data)
    rig.check(second, two.data)
    assert {first.file_name, second.file_name} == {"a.bin", "a (1).bin"}


async def test_name_taken_while_running(rig, server):
    res, item = await paused_halfway(rig, server)
    (rig.folder / "a.bin").write_text("mine")
    await rig.manager.resume(item.id)
    await finish(rig, item)
    rig.check(item, res.data)
    assert item.file_name == "a (1).bin"
    assert (rig.folder / "a.bin").read_text() == "mine"


# ---- commands at bad moments ----


async def test_restart_while_running(rig, server):
    res = server.add("/a.bin", size=2 * MB, rate=500_000)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    server.replace("/a.bin", make_data(MB, seed=3), '"v2"')
    res.rate = None
    await rig.manager.restart(item.id)
    await finish(rig, item)
    rig.check(item, res.data)
    assert item.file_name == "a.bin"


async def test_remove_while_running(rig, server):
    server.add("/a.bin", size=2 * MB, rate=500_000)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    await rig.manager.remove(item.id, delete_file=True)
    assert rig.store.all() == [] and not rig.manager.items
    assert not list(rig.folder.iterdir())
    rig.events.clear()
    await asyncio.sleep(0.2)
    assert not rig.events  # nothing is still working in the background


async def test_refresh_link_while_running(rig, server):
    res = server.add("/old.bin", size=2 * MB, rate=500_000)
    server.add("/new.bin", res.data)
    server.add("/other.bin", size=2 * MB, seed=5, etag='"other"')
    item = await rig.add(server.url("/old.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    with pytest.raises(FileChanged):
        await rig.manager.refresh_link(item.id, server.url("/other.bin"))
    assert item.url == server.url("/old.bin")
    server.hits.clear()
    await rig.manager.refresh_link(item.id, server.url("/new.bin"))
    await finish(rig, item)
    rig.check(item, res.data)
    assert {h.path for h in server.hits} == {"/new.bin"}
    assert 0 not in first_bytes_asked(server)  # it continued


async def test_pause_during_checksum(rig, server, monkeypatch):
    res = server.add("/a.bin", size=MB)
    began, real = threading.Event(), files.file_hash

    def slow(path, kind, stop):
        began.set()
        stop.wait(5)
        return real(path, kind, stop)

    monkeypatch.setattr(files, "file_hash", slow)
    right = hashlib.sha256(res.data).hexdigest()
    item = await rig.add(server.url("/a.bin"), checksum=right)
    assert await asyncio.to_thread(began.wait, 5)
    async with asyncio.timeout(2):
        await rig.manager.pause(item.id)
    assert item.status is Status.PAUSED
    assert not rig.path(item).exists()
    monkeypatch.setattr(files, "file_hash", real)
    server.hits.clear()
    await rig.manager.resume(item.id)
    await finish(rig, item)
    rig.check(item, res.data)
    assert not server.hits  # every byte was already here


async def test_pausing_twice_during_the_final_rename(rig, server, monkeypatch):
    """A virus scanner can hold the file for seconds, so the user may click Pause twice."""
    res = server.add("/a.bin", size=100_000)
    began, real = threading.Event(), files.move_to_final

    def slow(*args):
        began.set()
        time.sleep(0.5)
        return real(*args)

    monkeypatch.setattr(files, "move_to_final", slow)
    item = await rig.add(server.url("/a.bin"))
    assert await asyncio.to_thread(began.wait, 5)
    first = asyncio.create_task(rig.manager.pause(item.id))
    await asyncio.sleep(0.1)
    await rig.manager.pause(item.id)
    await first
    await asyncio.sleep(0.7)  # the rename has surely ended now
    assert rig.path(item).exists()
    rig.check(item, res.data)


@pytest.mark.parametrize("command", ["resume", "restart"])
async def test_command_sent_as_soon_as_a_download_fails(rig, server, command):
    res = server.add("/a.bin", size=100_000, fail_status=404, fail_times=1)
    answers = []

    def emit(event):
        rig.events.append(event)
        if isinstance(event, ev.StatusChanged) and event.status is Status.FAILED:
            action = getattr(rig.manager, command)
            answers.append(asyncio.create_task(action(event.download_id)))

    rig.manager.emit = emit
    item = await rig.add(server.url("/a.bin"))
    await finish(rig, item)
    await asyncio.gather(*answers)
    await finish(rig, item)
    assert len(answers) == 1
    rig.check(item, res.data)


# ---- connections ----


@pytest.mark.parametrize("size", [1, 10, 200_000])
async def test_many_connections_on_a_tiny_file(rig, server, size):
    rig.config.min_split = 1
    res = server.add("/a.bin", size=size)
    item = await rig.add(server.url("/a.bin"), max_connections=1000)
    await finish(rig, item, 20)
    rig.check(item, res.data)
    assert res.peak <= 32


async def test_refused_connection_does_not_delay_a_finished_file(rig):
    """One connection is told to wait 4 seconds. The other one gets everything long before."""
    data = make_data(MB)
    refused = threading.Event()

    def answer(request, start, end):
        if start and not refused.is_set():
            refused.set()
            return reply(request, 503, {"Retry-After": "4", "Content-Length": 0})
        part = data[start : end + 1]
        headers = {"Content-Range": f"bytes {start}-{end}/{len(data)}", "ETag": '"v1"'}
        reply(request, 206, headers | {"Content-Length": len(part)}, part)

    with odd_server(answer) as (url, _):
        began = time.monotonic()
        item = await rig.add(url, max_connections=2)
        await finish(rig, item)
        took = time.monotonic() - began
    rig.check(item, data)
    assert refused.is_set()
    assert took < 2, f"all bytes had arrived, but finishing took {took:.1f} s"


# ---- a new manager on the same database ----


@pytest.mark.parametrize("ending", ["closed", "crashed"])
async def test_resume_after_the_app_starts_again(rig, server, monkeypatch, ending):
    res = server.add("/a.bin", size=2 * MB, rate=500_000)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 400_000)
    if ending == "crashed":  # later saves are lost, as if the process had died here
        monkeypatch.setattr(rig.store, "update", lambda *args: None)
        monkeypatch.setattr(rig.store, "save_progress", lambda *args: None)
    await rig.manager.close()
    rig.db.close()
    rig.open()
    again = rig.manager.items[item.id]
    assert again is not item and again.status is Status.PAUSED
    assert 0 < again.done_bytes < 2 * MB
    res.rate = None
    server.hits.clear()
    await rig.manager.resume(again.id)
    await finish(rig, again)
    rig.check(again, res.data)
    assert 0 not in first_bytes_asked(server)  # it continued
