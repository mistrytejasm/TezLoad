import io
import json
import struct

import pytest
from hypothesis import given
from hypothesis import strategies as st

from tezload.ipc import framing
from tezload.ipc.protocol import MAX_IN, MAX_OUT


class Trickle(io.BytesIO):
    """A stream that returns at most 3 bytes for each read."""

    def read(self, size=-1):
        return super().read(min(size, 3) if size >= 0 else 3)


def frame(body: bytes) -> bytes:
    return struct.pack("<I", len(body)) + body


def test_write_then_read():
    stream = io.BytesIO()
    framing.write_frame(stream, framing.encode({"name": "हिन्दी"}))
    framing.write_frame(stream, b"{}")
    stream.seek(0)
    assert framing.decode(framing.read_frame(stream)) == {"name": "हिन्दी"}
    assert framing.read_frame(stream) == b"{}"
    assert framing.read_frame(stream) is None


def test_partial_reads_are_joined():
    assert framing.read_frame(Trickle(frame(b'{"a": 12345}'))) == b'{"a": 12345}'


@pytest.mark.parametrize("data", [b"", b"\x01", b"\x05\0\0\0", b"\x05\0\0\0ab"])
def test_a_cut_message_counts_as_the_end(data):
    assert framing.read_frame(io.BytesIO(data)) is None


def test_too_large_message_is_skipped_and_the_next_one_still_works():
    stream = io.BytesIO(frame(b"x" * (MAX_IN + 1)) + frame(b"{}"))
    with pytest.raises(framing.TooLarge):
        framing.read_frame(stream)
    assert framing.read_frame(stream) == b"{}"


def test_writing_too_much_is_refused():
    stream = io.BytesIO()
    with pytest.raises(framing.TooLarge):
        framing.write_frame(stream, b"x" * (MAX_OUT + 1))
    assert stream.getvalue() == b""


@pytest.mark.parametrize(
    "body",
    [
        b"",
        b"{",
        b"\xff\xfe",
        b'{"a": NaN}',
        b'{"a": Infinity}',
        b"9" * 10_000,
        b"[" * 200_000,
        '{"a": 1}'.encode("utf-16"),
    ],
)
def test_bad_json_is_always_a_value_error(body):
    with pytest.raises(ValueError):
        framing.decode(body)


def test_a_broken_character_can_still_be_encoded():
    body = framing.encode({"id": "\ud800"})
    assert json.loads(body.decode("utf-8")) == {"id": "\ud800"}


@pytest.mark.parametrize("msg", [None, [], {}, {"id": 5}, {"id": ""}, {"id": "x" * 65}])
def test_no_usable_id(msg):
    assert framing.request_id(msg) == ""


def test_usable_id():
    assert framing.request_id({"id": "abc"}) == "abc"


@given(st.lists(st.binary(max_size=50), max_size=8), st.lists(st.integers(1, 40), min_size=1))
def test_frame_buffer_finds_every_message_however_it_is_cut(bodies, sizes):
    data = b"".join(frame(b) for b in bodies)
    buffer, found, at, turn = framing.FrameBuffer(), [], 0, 0
    while at < len(data):
        size = sizes[turn % len(sizes)]
        buffer.feed(data[at : at + size])
        at, turn = at + size, turn + 1
        while (body := buffer.next()) is not None:
            found.append(body)
    assert found == bodies


def test_frame_buffer_refuses_a_large_length_before_the_body_arrives():
    buffer = framing.FrameBuffer()
    buffer.feed(struct.pack("<I", MAX_IN + 1))
    with pytest.raises(framing.TooLarge):
        buffer.next()
