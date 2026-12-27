"""Message framing: a 4-byte length, then UTF-8 JSON. No Qt, so the native host starts fast."""

import json
import struct
from typing import Any

from tezload.ipc.protocol import MAX_IN, MAX_OUT

# Native order for the browser. On Windows this is little-endian, the same as on our pipe.
HEADER = struct.Struct("=I")
CHUNK = 64 * 1024


class TooLarge(ValueError):
    pass


def _refuse_constant(name: str):
    raise ValueError(f"{name} is not valid JSON")


def decode(body: bytes) -> Any:
    """Raises only ValueError, whatever the bytes are."""
    try:
        return json.loads(bytes(body).decode("utf-8"), parse_constant=_refuse_constant)
    except RecursionError:
        raise ValueError("nested too deeply") from None


def encode(obj: Any) -> bytes:
    try:
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    except UnicodeEncodeError:  # half of a surrogate pair, which UTF-8 cannot hold
        return json.dumps(obj, separators=(",", ":")).encode("ascii")


def request_id(msg: Any) -> str:
    """The id for an error reply, or "" when the message has no valid one."""
    value = msg.get("id") if isinstance(msg, dict) else None
    return value if isinstance(value, str) and len(value) <= 64 else ""


def _read_exact(stream, size: int) -> bytes | None:
    data = bytearray()
    while len(data) < size:
        part = stream.read(size - len(data))
        if not part:
            return None
        data += part
    return bytes(data)


def read_frame(stream) -> bytes | None:
    """The next body, or None at the end. After TooLarge, the next call reads the next message."""
    head = _read_exact(stream, HEADER.size)
    if head is None:
        return None
    (length,) = HEADER.unpack(head)
    if length <= MAX_IN:
        return _read_exact(stream, length)
    while length:
        part = stream.read(min(length, CHUNK))
        if not part:
            return None
        length -= len(part)
    raise TooLarge("message too large")


def write_frame(stream, body: bytes) -> None:
    if len(body) > MAX_OUT:
        raise TooLarge("message too large, send it in pages")
    stream.write(HEADER.pack(len(body)) + body)
    stream.flush()


class FrameBuffer:
    """Collects bytes that arrive in any sizes and returns whole messages."""

    def __init__(self):
        self._data = bytearray()

    def feed(self, data: bytes) -> None:
        self._data += data

    def next(self) -> bytes | None:
        start = HEADER.size
        if len(self._data) < start:
            return None
        (length,) = HEADER.unpack_from(self._data)
        if length > MAX_IN:
            raise TooLarge("message too large")
        if len(self._data) < start + length:
            return None
        body = bytes(self._data[start : start + length])
        del self._data[: start + length]
        return body
