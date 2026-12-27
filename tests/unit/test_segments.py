import pytest
from hypothesis import given
from hypothesis import strategies as st

from tezload.core.models import SegmentState
from tezload.engine.segments import SegmentMap


@given(
    size=st.integers(1, 5000),
    connections=st.integers(1, 12),
    min_split=st.integers(1, 700),
    steps=st.lists(st.tuples(st.integers(0, 11), st.integers(0, 900), st.booleans()), max_size=200),
)
def test_every_byte_is_written_exactly_once(size, connections, min_split, steps):
    """Random splits, stops and restarts, played on a pretend file."""
    smap = SegmentMap(size, connections, min_split)
    written = bytearray(size)
    running = []

    def write(seg, count):
        data = smap.accept(seg, b"\1" * count)
        for i in range(seg.pos, seg.pos + len(data)):
            written[i] += 1
        seg.pos += len(data)

    for pick, count, stop in steps:
        if len(running) < connections and (seg := smap.next_work()):
            running.append(seg)
        if running:
            seg = running[pick % len(running)]
            write(seg, count)
            if stop or not seg.remaining:
                seg.active = False
                running.remove(seg)
        if stop and count % 7 == 0:  # the app restarts
            smap = SegmentMap.restore(size, smap.states(), min_split)
            running = []
        assert smap.done_bytes == sum(written)
    for seg in running:
        seg.active = False
    while seg := smap.next_work():
        write(seg, seg.remaining)
        seg.active = False
    assert smap.done and set(written) == {1}


@pytest.mark.parametrize(
    "states",
    [
        [],
        [(0, 0, 98, 0)],
        [(0, 0, 49, 0), (1, 51, 99, 51)],
        [(0, 0, 50, 0), (1, 50, 99, 50)],
        [(0, 0, 99, 101)],
        [(0, 10, 99, 10)],
        [(3, 0, 99, 0)],
    ],
)
def test_damaged_saved_segments_are_refused(states):
    with pytest.raises(ValueError):
        SegmentMap.restore(100, [SegmentState(*s) for s in states])


def test_bad_sizes():
    with pytest.raises(ValueError):
        SegmentMap(0, 1)
