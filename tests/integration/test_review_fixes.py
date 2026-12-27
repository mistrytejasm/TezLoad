"""One test for each problem found in the Phase 1 review."""

import asyncio
import sys
import time

import pytest

from tests.server.ftp import FtpServer
from tests.server.proxy import ProxyServer
from tests.server.server import TestServer
from tezload.core.models import ErrorCode, RequestContext, Status
from tezload.engine import files
from tezload.engine.ftp_task import FtpConnection

MB = 1024 * 1024


def test_database_commits_survive_power_loss(tmp_path):
    from tezload.storage.db import open_database

    db = open_database(tmp_path / "x.db")
    assert db.execute("PRAGMA synchronous").fetchone()[0] == 2  # FULL
    db.close()


async def test_many_commands_during_a_slow_rename(rig, server, monkeypatch):
    real = files.move_to_final

    def slow(*args):
        time.sleep(0.5)
        return real(*args)

    monkeypatch.setattr(files, "move_to_final", slow)
    res = server.add("/a.bin", size=1000)
    item = await rig.add(server.url("/a.bin"))
    while not (item.done_bytes == 1000):
        await asyncio.sleep(0.01)
    job = rig.manager._jobs[item.id]
    pauses = [asyncio.create_task(rig.manager.pause(item.id)) for _ in range(3)]
    await asyncio.sleep(0.05)
    job.cancel()  # even a direct second cancel must not abandon the rename
    await asyncio.gather(*pauses)
    rig.check(item, res.data)
    assert len(list(rig.folder.iterdir())) == 1


async def test_overlapping_commands_are_safe(rig, server):
    res = server.add("/a.bin", size=MB, rate=2_000_000)
    item = await rig.add(server.url("/a.bin"), max_connections=3)
    manager = rig.manager
    for _ in range(8):
        await asyncio.sleep(0.03)
        await asyncio.gather(
            manager.pause(item.id),
            manager.restart(item.id),
            manager.pause(item.id),
            manager.resume(item.id),
            manager.restart(item.id),
        )
    await manager.wait(item.id)
    rig.check(item, res.data)
    assert len(list(rig.folder.iterdir())) == 1


async def test_missing_drive_keeps_the_progress(rig, server, monkeypatch):
    res = server.add("/a.bin", size=MB, rate=400_000)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    await rig.manager.pause(item.id)
    done = item.done_bytes
    monkeypatch.setattr(files, "drive_ready", lambda folder: False)
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.DISK_ERROR)
    monkeypatch.setattr(files, "drive_ready", lambda folder: True)
    assert item.done_bytes == done and item.temp_path
    res.rate = None
    server.hits.clear()
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, res.data)
    assert not any(h.headers["range"].startswith("bytes=0-5") for h in server.hits)


async def test_other_sites_get_only_the_origin_as_referrer(rig, server):
    with TestServer() as other:
        other.add("/file.bin", size=1000)
        server.add("/go", redirect=other.url("/file.bin"))
        context = RequestContext(referrer=server.url("/page?token=SECRET"))
        await rig.get(server.url("/go"), context=context)
        assert {h.headers["referer"] for h in other.hits} == {server.url("/")}
        assert server.hits[0].headers["referer"] == server.url("/page?token=SECRET")


async def test_redirect_passwords_are_not_saved(rig, server):
    res = server.add("/a.bin", size=1000)
    server.add("/go", redirect=server.url("/a.bin").replace("//", "//raj:SECRET@"))
    item = await rig.get(server.url("/go"))
    rig.check(item, res.data)
    assert rig.store.get(item.id).final_url == server.url("/a.bin")


def test_ftp_writes_nothing_after_stop(rig):
    link = FtpConnection("ftp://e.com/a", RequestContext(), rig.config)
    got = []

    class Data:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def recv(self, size):
            link.stopped.set()  # stop() arrives while recv is running
            return b"still encrypted"

    link.ftp = type("Ftp", (), {"transfercmd": lambda self, *a, **k: Data()})()
    link.read(0, got.append)
    assert got == []


async def test_ftp_does_not_go_around_a_system_proxy(rig, monkeypatch):
    monkeypatch.setenv("FTP_PROXY", "http://127.0.0.1:9")
    monkeypatch.delenv("NO_PROXY", raising=False)
    with FtpServer() as ftp:
        ftp.files["a"] = b"x"
        item = await rig.get(ftp.url("a"))
        assert item.error_code is ErrorCode.UNSUPPORTED and not ftp.commands


async def test_wrong_socks_login_fails_at_once(rig, server):
    server.add("/a.bin", size=10)
    with ProxyServer("socks5", ("raj", "pw")) as proxy:
        rig.config.proxy = proxy.url.replace("//", "//raj:wrong@")
        item = await rig.get(server.url("/a.bin"))
    assert item.error_code is ErrorCode.AUTH


@pytest.mark.parametrize("text", ["407 Proxy Authentication Required"])
def test_wrong_proxy_login_on_https_is_clear(text):
    import httpx

    from tezload.engine.net import _explain

    assert _explain(httpx.ProxyError(text)).code is ErrorCode.AUTH


async def test_refresh_does_not_repeat_a_finished_download(rig, server):
    res = server.add("/a.bin", size=1000)
    item = await rig.get(server.url("/a.bin"))
    await rig.manager.refresh_link(item.id, server.url("/a.bin?new"))
    rig.check(item, res.data)
    assert len(list(rig.folder.iterdir())) == 1


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows has drive letters")
def test_drive_ready(tmp_path):
    import string

    assert files.drive_ready(tmp_path / "missing folder")
    unused = next(d for d in string.ascii_uppercase if not files.Path(f"{d}:/").exists())
    assert not files.drive_ready(files.Path(f"{unused}:/downloads"))


def test_many_programs_can_create_the_database_together(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    from tezload.storage.db import open_database

    def open_and_close(path):
        open_database(path).close()

    for turn in range(10):
        path = tmp_path / f"{turn}.db"
        with ThreadPoolExecutor(8) as pool:
            list(pool.map(open_and_close, [path] * 8))
        db = open_database(path)
        assert db.execute("SELECT count(*) FROM downloads").fetchone()[0] == 0
        db.close()
