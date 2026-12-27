import asyncio
import datetime as dt
import os
import time
import uuid

import pytest

from tezload import config
from tezload.core import startup
from tezload.core.categories import DEFAULTS, clean_extensions, find_category, folder_of
from tezload.core.limiter import TokenBucket
from tezload.core.models import Queue, Schedule
from tezload.core.scheduler import Scheduler, check_schedule, is_open, last_action

T = dt.datetime.fromisoformat  # 2026-01-05 is a Monday


@pytest.mark.parametrize(
    ("name", "mime", "category"),
    [
        ("a.zip", None, "Compressed"),
        ("a.tar.gz", None, "Compressed"),
        ("a.PDF", None, "Documents"),
        ("a.mp3", None, "Music"),
        ("a.mp4", "application/octet-stream", "Video"),
        ("a.exe", None, "Programs"),
        ("video", "video/x-unknown", "Video"),
        ("report", "application/pdf; charset=x", "Documents"),
        ("a.bin", None, None),
        ("a.zip", "video/mp4", "Compressed"),  # the extension wins
    ],
)
def test_b1_categories(name, mime, category):
    found = find_category(DEFAULTS, name, mime)
    assert (found.name if found else None) == category


def test_b1_folders_and_extensions():
    assert folder_of(DEFAULTS[0], "D:\\x") == os.path.join("D:\\x", "Compressed")
    assert folder_of(None, "D:\\x") == "D:\\x"
    assert clean_extensions([" .ZIP", "*.rar", "zip", ""]) == ["zip", "rar"]


NIGHT = Schedule("23:00", "06:00", days=[0, 1])


def test_b3_windows_over_midnight():
    assert is_open(NIGHT, T("2026-01-05T23:30"))
    assert is_open(NIGHT, T("2026-01-07T05:59"))  # started on Tuesday
    assert not is_open(NIGHT, T("2026-01-07T06:00"))
    assert not is_open(NIGHT, T("2026-01-07T23:30"))  # Wednesday was not chosen
    assert not is_open(Schedule("23:00", days=[0]), T("2026-01-05T23:30"))


def test_b3_fake_clock():
    now = T("2026-01-05T22:59:50")
    clock = Scheduler(lambda: now)
    queues = [Queue("Night", schedule=NIGHT, id=2), Queue("Main", id=1)]
    assert clock.due(queues) == []
    now = T("2026-01-05T23:00:00")
    assert clock.due(queues) == [(2, "start")]
    now = T("2026-01-05T23:00:05")
    assert clock.due(queues) == []
    now = T("2026-01-06T06:00:01")
    assert clock.due(queues) == [(2, "stop")]
    now = T("2026-01-06T09:00:00")
    assert clock.due(queues) == []
    now = T("2026-01-07T02:00:00")  # the PC slept through the start time
    assert clock.due(queues) == [(2, "start")]
    now = T("2026-01-20T02:00:00")  # slept two weeks, and woke inside Monday night's window
    assert clock.due(queues) == [(2, "start")]
    now = T("2026-01-23T12:00:00")  # slept again: both windows are over
    assert clock.due(queues) == [(2, "stop")]
    now = T("2026-01-10T02:00:00")  # the clock was set back
    assert clock.due(queues) == []
    assert Scheduler(lambda: T("2026-01-06T01:00")).due(queues) == [(2, "start")]


def test_b3_one_time():
    once = Schedule("08:00", "09:00", date="2026-01-10")
    assert last_action(once, T("2026-01-10T07:59"), T("2026-01-10T08:00")) == "start"
    assert last_action(once, T("2026-01-10T08:30"), T("2026-01-10T09:00")) == "stop"
    assert last_action(once, T("2026-01-17T07:59"), T("2026-01-17T08:00")) is None


@pytest.mark.parametrize(
    "bad",
    [
        Schedule("25:00", days=[1]),
        Schedule("08:00", "08:00", days=[1]),
        Schedule("08:00"),
        Schedule("08:00", days=[7]),
        Schedule("08:00", date="2026-02-30"),
    ],
)
def test_b3_wrong_schedules(bad):
    with pytest.raises(ValueError):
        check_schedule(bad)


@pytest.mark.skipif(not config.WINDOWS, reason="the registry is only in Windows")
def test_e3_start_with_windows_uses_one_value():
    import winreg

    key = rf"Software\TezLoadTest\{uuid.uuid4()}"
    try:
        startup.set_start_with_windows(True, key)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as opened:
            assert winreg.QueryValueEx(opened, "TezLoad")[0].endswith("--minimized")
        startup.set_start_with_windows(False, key)
        startup.set_start_with_windows(False, key)
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as opened:
            assert winreg.QueryInfoKey(opened)[1] == 0
    finally:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)


async def test_a9_short_stalls_do_not_lower_the_speed():
    bucket = TokenBucket(1_000_000)
    began = time.monotonic()
    for _ in range(5):
        await asyncio.sleep(0.3)  # for example, a slow disk
        for _ in range(6):
            await bucket.take(50_000)
    assert 1.4 <= time.monotonic() - began <= 1.75  # 1.5 MB at 1 MB/s


async def test_a9_long_breaks_do_not_allow_a_big_burst():
    bucket = TokenBucket(100_000)
    bucket._last -= 60  # as if nothing was downloaded for a minute
    began = time.monotonic()
    await bucket.take(100_000)
    assert time.monotonic() - began >= 0.45
