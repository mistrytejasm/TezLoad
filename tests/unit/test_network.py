"""The speed of the whole network. The numbers come from the test, not from Windows."""

import sys

import pytest

from tezload.core import network
from tezload.core.network import NetworkMeter
from tezload.engine import transfer
from tezload.ui import formatting


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(transfer.time, "monotonic", lambda: now[0])
    return now


def run(clock, readings) -> list[float | None]:
    source = iter(readings)
    meter = NetworkMeter(lambda: next(source))
    speeds = []
    for _ in readings:
        speeds.append(meter.update())
        clock[0] += 1
    return speeds


def test_all_adapters_together(clock):
    assert run(clock, [{1: 500, 2: 0}, {1: 1500, 2: 200}, {1: 2500, 2: 400}]) == [0, 1200, 1200]


def test_it_ends_at_zero(clock):
    speeds = run(clock, [{1: 0}, {1: 9000}] + [{1: 9000}] * 6)
    assert speeds[1] == 9000 and speeds[-1] == 0


def test_new_and_restarted_adapters_are_no_downloads(clock):
    # 2 connects with a high counter, 1 starts again from zero, then both receive 100.
    readings = [{1: 5000}, {1: 5100, 2: 10**12}, {1: 0, 2: 10**12}, {1: 100, 2: 10**12 + 100}]
    assert max(run(clock, readings)) <= 100


def test_no_connection_and_no_answer(clock):
    assert run(clock, [{1: 5}, {}, {1: 10**9}]) == [0, 0, 0]
    assert run(clock, [None]) == [None]


@pytest.mark.skipif(sys.platform != "win32", reason="only for Windows")
def test_real_counters_only_grow():
    first, second = network.received(), network.received()
    assert first is not None and all(second.get(i, n) >= n for i, n in first.items())


@pytest.mark.parametrize(
    ("rate", "text"),
    [(0, "0 KB/s (0.0 Mbit/s)"), (12_500_000, "11.9 MB/s (100 Mbit/s)")],
)
def test_text(rate, text):
    assert formatting.network(rate) == text
