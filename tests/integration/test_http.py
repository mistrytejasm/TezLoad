"""Features A1 to A11 over HTTP, with the real engine and the local server."""

import asyncio
import hashlib
import logging
import random
import sys
import time

import pytest

from tests.server.proxy import ProxyServer
from tests.server.server import TestServer
from tezload.core import events as ev
from tezload.core.models import Credentials, ErrorCode, RequestContext, Status
from tezload.engine.errors import DownloadError, FileChanged

MB = 1024 * 1024


def ranges(server, path):
    return [h.headers.get("range") for h in server.hits if h.path.split("?")[0] == path]


# ---- A1, A2 ----


async def test_a1_200mb_with_8_connections(rig, server):
    data = random.Random(1).randbytes(200 * MB)
    res = server.add("/big.bin", data)
    rig.config.min_split = MB
    item = await rig.get(server.url("/big.bin"), max_connections=8)
    rig.check(item, data)
    assert res.peak == 8


async def test_a2_slow_segment_is_split(rig, server):
    # The second half is slow for each connection, so free connections must help with it.
    res = server.add("/a.bin", size=2 * MB, rate=300_000, slow_from=MB)
    began = time.monotonic()
    item = await rig.get(server.url("/a.bin"), max_connections=4)
    took = time.monotonic() - began
    rig.check(item, res.data)
    assert len(ranges(server, "/a.bin")) > 1 + 4  # the probe, 4 first segments, then splits
    assert took < 2.0  # without splitting, one slow segment alone needs 1.75 s plus the rest


# ---- A3, A4 ----


async def test_a3_pause_and_resume_10_times(rig, server):
    res = server.add("/a.bin", size=6 * MB, rate=600_000)
    item = await rig.add(server.url("/a.bin"), max_connections=4)
    for turn in range(1, 11):
        await rig.reach(item, turn * 400_000)
        await rig.manager.pause(item.id)
        assert item.status is Status.PAUSED
        saved = rig.store.get(item.id)
        assert saved.done_bytes >= turn * 400_000
        size_now = saved.done_bytes
        await asyncio.sleep(0.05)
        assert rig.store.get(item.id).done_bytes == size_now  # it really stopped
        rig.events.clear()
        res.rate = 600_000 if turn < 10 else None
        await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, res.data)


async def test_pause_before_the_job_begins(rig, server):
    res = server.add("/a.bin", size=1000)
    item = await rig.add(server.url("/a.bin"))
    await rig.manager.pause(item.id)
    assert item.status is Status.PAUSED
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, res.data)


async def test_pausing_at_random_moments_is_always_safe(rig, server):
    res = server.add("/a.bin", size=300_000)
    dice = random.Random(5)
    for _ in range(25):
        item = await rig.add(server.url("/a.bin"), max_connections=3)
        while item.status is not Status.COMPLETED:
            await asyncio.sleep(dice.random() * 0.06)
            await rig.manager.pause(item.id)
            assert item.status in (Status.PAUSED, Status.COMPLETED)
            await rig.manager.resume(item.id)
        await rig.manager.wait(item.id)
        rig.check(item, res.data)
    assert len(list(rig.folder.iterdir())) == 25


async def test_a4_file_is_flushed_before_positions_are_saved(rig, server, monkeypatch):
    from tezload.engine.files import PartFile

    order = []
    sync, save = PartFile.sync, rig.store.save_progress
    monkeypatch.setattr(PartFile, "sync", lambda self: (order.append("sync"), sync(self))[1])
    monkeypatch.setattr(rig.store, "save_progress", lambda *a: (order.append("save"), save(*a))[1])
    res = server.add("/a.bin", size=MB, rate=500_000)
    rig.check(await rig.get(server.url("/a.bin"), max_connections=2), res.data)
    assert order.count("save") >= 3
    assert all(order[i - 1] == "sync" for i, step in enumerate(order) if step == "save")


async def test_broken_saved_positions_start_again(rig, server):
    res = server.add("/a.bin", size=MB, rate=400_000)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    await rig.manager.pause(item.id)
    item.segments[0].end -= 5  # a hole
    res.rate = None
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, res.data)


# ---- A5, A6 ----


async def test_a5_no_range_support(rig, server):
    res = server.add("/a.bin", size=MB, ranges=False, drop_after=1000, drop_times=1)
    item = await rig.get(server.url("/a.bin"))
    rig.check(item, res.data)
    assert not item.resumable
    assert rig.has(ev.ResumeUnavailable)
    assert res.peak == 1


async def test_a5_pause_without_ranges_starts_again(rig, server):
    res = server.add("/a.bin", size=MB, ranges=False, rate=500_000)
    item = await rig.add(server.url("/a.bin"))
    await rig.reach(item, 100_000)
    await rig.manager.pause(item.id)
    res.rate = None
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, res.data)


async def test_empty_file(rig, server):
    server.add("/a.bin", b"")
    rig.check(await rig.get(server.url("/a.bin")), b"")


@pytest.mark.parametrize("when", ["paused", "running"])
@pytest.mark.parametrize("new_size", [2 * MB, MB])
async def test_a6_changed_file_is_never_joined(rig, server, when, new_size):
    res = server.add("/a.bin", size=2 * MB, rate=300_000)
    new = random.Random(9).randbytes(new_size)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    if when == "paused":
        await rig.manager.pause(item.id)
        server.replace("/a.bin", new, '"v2"')
        await rig.manager.resume(item.id)
    else:
        server.replace("/a.bin", new, '"v2"')
        # Break the open connections, so that the engine has to ask again.
        server.stopping.set()
        await asyncio.sleep(0.3)
        server.stopping.clear()
    await rig.manager.wait(item.id)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.FILE_CHANGED)
    assert rig.has(ev.FileChangedOnServer)
    assert not rig.path(item).exists()
    await rig.manager.resume(item.id)  # resuming again must not get around the question
    await rig.manager.wait(item.id)
    assert item.error_code is ErrorCode.FILE_CHANGED
    res.rate = None
    await rig.manager.restart(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, new)


async def test_a6_last_modified_is_used_without_a_strong_etag(rig, server):
    old, new = "Mon, 05 Jan 2026 10:00:00 GMT", "Tue, 06 Jan 2026 10:00:00 GMT"
    res = server.add("/a.bin", size=MB, rate=300_000, etag='W/"x"', last_modified=old)
    item = await rig.add(server.url("/a.bin"), max_connections=2)
    await rig.reach(item, 100_000)
    await rig.manager.pause(item.id)
    res.last_modified = new
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    assert item.error_code is ErrorCode.FILE_CHANGED


# ---- A7 ----


async def test_a7_dropped_connections(rig, server):
    res = server.add("/a.bin", size=3 * MB, drop_after=100_000, drop_times=12)
    rig.check(await rig.get(server.url("/a.bin"), max_connections=4), res.data)


@pytest.mark.parametrize("status", [429, 503])
async def test_a7_respects_retry_after(rig, server, status):
    res = server.add("/a.bin", size=1000, fail_status=status, fail_times=2, retry_after="1")
    began = time.monotonic()
    rig.check(await rig.get(server.url("/a.bin")), res.data)
    assert time.monotonic() - began >= 2


async def test_a7_errors_in_the_middle(rig, server):
    res = server.add("/a.bin", size=2 * MB, rate=1_000_000)
    item = await rig.add(server.url("/a.bin"), max_connections=4)
    await rig.reach(item, 100_000)
    res.fail_status, res.fail_times = 503, 6
    res.drop_after, res.drop_times = 1000, 4
    await rig.manager.wait(item.id)
    rig.check(item, res.data)


async def test_a7_gives_up_and_can_be_continued(rig, server):
    res = server.add("/a.bin", size=1000, fail_status=500, fail_times=-1)
    item = await rig.get(server.url("/a.bin"))
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.HTTP_STATUS)
    assert len(server.hits) == 1 + rig.config.max_retries
    res.fail_times = 0
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, res.data)


async def test_a7_very_long_retry_after_is_reported(rig, server):
    server.add("/a.bin", size=1000, fail_status=503, fail_times=-1, retry_after="7200")
    item = await rig.get(server.url("/a.bin"))
    assert item.status is Status.FAILED and "120 minutes" in item.error_text


async def test_server_that_allows_only_two_connections(rig, server):
    res = server.add("/a.bin", size=2 * MB, rate=2_000_000, max_connections=2)
    rig.check(await rig.get(server.url("/a.bin"), max_connections=8), res.data)


# ---- A8 ----


async def test_a8_refresh_expired_link(rig, server):
    res = server.add("/old.bin", size=2 * MB, rate=300_000)
    server.add("/new.bin", res.data)
    server.add("/other.bin", size=2 * MB, seed=5, etag='"other"')
    server.add("/short.bin", res.data[:-1])
    item = await rig.add(server.url("/old.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    await rig.manager.pause(item.id)
    res.expires_at = 0
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.LINK_EXPIRED)
    done = item.done_bytes
    for wrong in ("/other.bin", "/short.bin"):
        with pytest.raises(FileChanged):
            await rig.manager.refresh_link(item.id, server.url(wrong))
        assert item.url == server.url("/old.bin") and item.done_bytes == done
    await rig.manager.refresh_link(item.id, server.url("/new.bin"))
    await rig.manager.wait(item.id)
    rig.check(item, res.data)
    probes, parts = ranges(server, "/new.bin")[:2], ranges(server, "/new.bin")[2:]
    assert probes == ["bytes=0-0"] * 2  # one checks the new link, one starts the download
    asked = [r.removeprefix("bytes=").split("-") for r in parts]
    assert all(int(first) > 0 for first, _ in asked)  # it continued, it did not start again


async def test_a8_expired_redirect_target_is_renewed_alone(rig, server):
    first = server.add("/cdn1", size=2 * MB, rate=300_000)
    server.add("/cdn2", first.data)
    link = server.add("/file.bin", redirect="/cdn1")
    item = await rig.add(server.url("/file.bin"), max_connections=2)
    await rig.reach(item, 200_000)
    link.redirect = "/cdn2"
    first.expires_at = 0
    server.stopping.set()
    await asyncio.sleep(0.3)
    server.stopping.clear()
    await rig.manager.wait(item.id)
    rig.check(item, first.data)


# ---- A9 ----


def time_downloads(rig):
    """Seconds from the first "downloading" to the last "completed". Connecting is not counted."""
    moments, keep = [], rig.manager.emit

    def emit(event):
        if isinstance(event, ev.StatusChanged):
            moments.append((time.monotonic(), event.status))
        keep(event)

    rig.manager.emit = emit
    return lambda: (
        max(t for t, status in moments if status is Status.COMPLETED)
        - min(t for t, status in moments if status is Status.DOWNLOADING)
    )


# 8 seconds are needed: a busy disk can delay the final save by half a second.
@pytest.mark.parametrize("scope", ["global", "single"])
async def test_a9_speed_limit(rig, server, scope):
    limit = 1_000_000
    res = server.add("/a.bin", size=8_000_000)
    if scope == "global":
        rig.manager.set_speed_limit(limit)
    seconds = time_downloads(rig)
    item = await rig.get(server.url("/a.bin"), speed_limit=limit if scope == "single" else None)
    rig.check(item, res.data)
    assert limit * 0.9 <= len(res.data) / seconds() <= limit * 1.1


async def test_a9_global_limit_is_shared_and_can_change(rig, server):
    server.add("/a.bin", size=4_000_000)
    rig.manager.set_speed_limit(1_000_000)
    seconds = time_downloads(rig)
    items = [await rig.add(server.url("/a.bin")) for _ in range(2)]
    for item in items:
        await rig.manager.wait(item.id)
    assert 7.2 <= seconds() <= 8.8
    rig.manager.set_speed_limit(1000)
    item = await rig.add(server.url("/a.bin"))
    await rig.reach(item, 1000)
    rig.manager.set_speed_limit(None)
    async with asyncio.timeout(5):
        await rig.manager.wait(item.id)
    assert item.status is Status.COMPLETED


# ---- A10 ----


@pytest.mark.parametrize("kind", ["http", "socks5"])
@pytest.mark.parametrize("login", [None, ("raj", "p:w")])
async def test_a10_proxy(rig, server, kind, login):
    res = server.add("/a.bin", size=MB)
    with ProxyServer(kind, login) as proxy:
        rig.config.proxy = proxy.url
        if login:
            rig.logins[proxy.url] = Credentials(*login)
        rig.check(await rig.get(server.url("/a.bin"), max_connections=3), res.data)
        assert len(proxy.used) >= 3


@pytest.mark.parametrize("kind", ["http", "socks5"])
async def test_a10_proxy_refuses_wrong_login(rig, server, kind):
    server.add("/a.bin", size=1000)
    with ProxyServer(kind, ("raj", "pw")) as proxy:
        rig.config.proxy = proxy.url
        item = await rig.get(server.url("/a.bin"))
    assert item.status is Status.FAILED
    assert not server.hits  # it never went around the proxy


async def test_a10_site_login(rig, server):
    res = server.add("/a.bin", size=MB, login=("raj", "s3cret"))
    item = await rig.get(server.url("/a.bin"))
    assert (item.status, item.error_code) == (Status.FAILED, ErrorCode.AUTH)
    rig.logins[server.url("")] = Credentials("raj", "s3cret")
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    rig.check(item, res.data)
    inline = server.url("/a.bin").replace("//", "//raj:s3cret@")
    second = await rig.get(inline)
    rig.check(second, res.data)
    assert "s3cret" not in second.url


async def test_logins_and_cookies_stay_with_their_site(rig, server):
    with TestServer() as other:
        res = other.add("/file.bin", size=1000)
        other_url = other.url("/file.bin").replace("127.0.0.1", "localhost")
        server.add("/go", redirect=other_url, cookie="s=1", login=("raj", "pw"))
        cookies = [{"name": "s", "value": "1", "domain": "127.0.0.1", "path": "/"}]
        context = RequestContext(cookies=cookies, credentials=Credentials("raj", "pw"))
        rig.check(await rig.get(server.url("/go"), context=context), res.data)
        for hit in other.hits:
            assert not {"cookie", "authorization"} & set(hit.headers)


# ---- A11 ----


@pytest.mark.parametrize("kind", ["md5", "sha256"])
async def test_a11_checksum(rig, server, kind):
    res = server.add("/a.bin", size=MB)
    right = hashlib.new(kind, res.data).hexdigest()
    rig.check(await rig.get(server.url("/a.bin"), checksum=right.upper()), res.data)
    wrong = await rig.get(server.url("/a.bin"), checksum=f"{kind}:{'0' * len(right)}")
    assert (wrong.status, wrong.error_code) == (Status.FAILED, ErrorCode.CHECKSUM)
    assert not rig.path(wrong).exists()
    with pytest.raises(DownloadError):
        await rig.add(server.url("/a.bin"), checksum="nonsense")


# ---- names, safety ----


async def test_names_from_the_server_stay_in_the_folder(rig, server):
    res = server.add("/x", size=10, disposition='attachment; filename="..\\\\..\\\\evil.exe"')
    item = await rig.get(server.url("/x"))
    rig.check(item, res.data)
    assert item.file_name == "evil.exe" and rig.path(item).parent == rig.folder
    if sys.platform == "win32":
        mark = open(f"{rig.path(item)}:Zone.Identifier").read()
        assert "ZoneId=3" in mark


async def test_existing_files_are_never_replaced(rig, server):
    server.add("/a.tar.gz", size=10)
    rig.folder.mkdir()
    (rig.folder / "a.tar.gz").write_text("mine")
    item = await rig.get(server.url("/a.tar.gz"))
    assert item.file_name == "a (1).tar.gz"
    assert (rig.folder / "a.tar.gz").read_text() == "mine"


async def test_nothing_secret_is_logged_or_shown(rig, server, caplog):
    caplog.set_level(logging.INFO)
    server.add("/a.bin", size=1000)
    context = RequestContext(cookies=[{"name": "s", "value": "SECRET", "domain": "127.0.0.1"}])
    await rig.get(server.url("/a.bin?token=SECRET"), context=context)
    rig.config.max_retries = 1  # Windows needs 2 seconds to report each refused connection
    failed = await rig.get("http://127.0.0.1:9/a?token=SECRET", context=context)
    assert failed.status is Status.FAILED
    assert "SECRET" not in caplog.text + repr(rig.events)


async def test_remove_deletes_only_what_was_asked(rig, server):
    server.add("/a.bin", size=1000)
    keep = await rig.get(server.url("/a.bin"))
    gone = await rig.get(server.url("/a.bin"))
    await rig.manager.remove(keep.id)
    await rig.manager.remove(gone.id, delete_file=True)
    assert [p.name for p in rig.folder.iterdir()] == [keep.file_name]
    assert rig.store.all() == []


async def test_commands_from_the_ui(rig, server):
    res = server.add("/a.bin", size=MB, rate=300_000)
    from tezload.core.models import Download

    item = Download(server.url("/a.bin"), "", str(rig.folder))
    await rig.manager.handle(ev.AddDownload(item))
    await rig.reach(item, 50_000)
    await rig.manager.handle(ev.PauseDownload(item.id))
    assert item.status is Status.PAUSED
    await rig.manager.handle(ev.RefreshLink(item.id, "javascript:alert(1)"))
    assert rig.events[-1].error_code is ErrorCode.UNSUPPORTED
    await rig.manager.handle(ev.SetSpeedLimit(None, item.id))
    res.rate = None
    await rig.manager.handle(ev.ResumeDownload(item.id))
    await rig.manager.wait(item.id)
    rig.check(item, res.data)
    await rig.manager.handle(ev.RemoveDownload(item.id))
    await rig.manager.handle(ev.PauseDownload(item.id))  # already gone: no crash
