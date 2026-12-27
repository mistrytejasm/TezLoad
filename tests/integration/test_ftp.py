"""Feature A10: FTP with resume."""

import time

import pytest

from tests.server.ftp import FtpServer
from tests.server.server import make_data
from tezload.core import events as ev
from tezload.core.models import ErrorCode, Status

DATA = make_data(2_000_000)


@pytest.fixture
def ftp():
    with FtpServer() as srv:
        srv.files["dir/my file.bin"] = DATA
        yield srv


LINK = "dir/my%20file.bin"


async def test_simple_and_login(rig, ftp):
    item = await rig.get(ftp.url(LINK))
    rig.check(item, DATA)
    assert item.file_name == "my file.bin"
    ftp.login = ("raj", "p@ss")
    bad = await rig.get(ftp.url(LINK))
    assert bad.error_code is ErrorCode.AUTH
    good = await rig.get(ftp.url(LINK, "raj:p%40ss@"))
    rig.check(good, DATA)
    assert "ss" not in good.url


async def test_pause_and_resume(rig, ftp):
    ftp.rate = 1_000_000
    item = await rig.add(ftp.url(LINK))
    for turn in (1, 2, 3):
        await rig.reach(item, turn * 300_000)
        await rig.manager.pause(item.id)
        assert item.status is Status.PAUSED
        await rig.manager.resume(item.id)
    ftp.rate = None
    await rig.manager.wait(item.id)
    rig.check(item, DATA)
    assert any(name == "REST" and int(value) > 1 for name, value in ftp.commands)


async def test_dropped_connection_continues(rig, ftp):
    ftp.drop_after, ftp.drop_times = 300_000, 3
    rig.check(await rig.get(ftp.url(LINK)), DATA)


async def test_changed_file(rig, ftp):
    ftp.rate = 500_000
    item = await rig.add(ftp.url(LINK))
    await rig.reach(item, 100_000)
    await rig.manager.pause(item.id)
    ftp.modified = "20260202120000"
    await rig.manager.resume(item.id)
    await rig.manager.wait(item.id)
    assert item.error_code is ErrorCode.FILE_CHANGED


async def test_old_server_without_resume(rig, ftp):
    ftp.can_resume = ftp.has_size = False
    item = await rig.get(ftp.url(LINK))
    rig.check(item, DATA)
    assert rig.has(ev.ResumeUnavailable)


async def test_missing_file_and_line_breaks(rig, ftp):
    assert (await rig.get(ftp.url("no.bin"))).error_code is ErrorCode.HTTP_STATUS
    evil = await rig.get(ftp.url("a%0d%0aDELE%20b"))
    assert evil.error_code is ErrorCode.UNSUPPORTED
    assert not any(name == "DELE" for name, _ in ftp.commands)


async def test_speed_limit_and_proxy_rule(rig, ftp):
    began = time.monotonic()
    rig.check(await rig.get(ftp.url(LINK), speed_limit=1_000_000), DATA)
    assert 1.8 <= time.monotonic() - began <= 2.25
    rig.config.proxy = "http://127.0.0.1:9"
    count = len(ftp.commands)
    assert (await rig.get(ftp.url(LINK))).error_code is ErrorCode.UNSUPPORTED
    assert len(ftp.commands) == count
