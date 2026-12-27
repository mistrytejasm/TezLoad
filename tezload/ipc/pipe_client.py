"""Talks to the running app over its named pipe, or over a Unix socket on Linux. No Qt: the native
host uses this too."""

import hashlib
import os
import time

from tezload import config
from tezload.ipc import framing
from tezload.ipc.protocol import MAX_OUT

if config.WINDOWS:
    import _winapi  # what multiprocessing uses; the only standard way to get pipe timeouts

    from tezload.ipc import winsec as security
else:
    import socket

    from tezload.ipc import unixsec as security

ERROR_FILE_NOT_FOUND = 2
ERROR_PIPE_BUSY = 231
# A false server may see who we are, but may not act as us.
SECURITY_IDENTIFICATION = 0x00100000 | 0x00010000


class PipeError(Exception):
    """`code` is one of the error codes in docs/PROTOCOL.md."""

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def pipe_name() -> str:
    folder = os.path.normcase(os.path.abspath(config.data_dir()))
    key = f"{security.user_sid()}|{folder}".encode("utf-8", "surrogatepass")
    return "tezload-" + hashlib.sha256(key).hexdigest()[:32]


class _Connection:
    """What Windows and Linux have in common: a deadline, and only our own app is trusted."""

    def __init__(self, deadline: float):
        self.deadline = deadline
        self.handle = self._open()
        try:
            self.server_pid = security.pipe_server_pid(self.handle)
            trusted = security.process_sid(self.server_pid) == security.user_sid()
        except OSError:
            trusted = False
        if not trusted:
            self.close()
            raise PipeError("app_not_running")

    def _left_ms(self) -> int:
        return max(0, int((self.deadline - time.monotonic()) * 1000))


class _NamedPipe(_Connection):
    def _open(self) -> int:
        path = security.PIPE_PREFIX + pipe_name()
        while True:
            try:
                return _winapi.CreateFile(
                    path,
                    _winapi.GENERIC_READ | _winapi.GENERIC_WRITE,
                    0,
                    _winapi.NULL,
                    _winapi.OPEN_EXISTING,
                    _winapi.FILE_FLAG_OVERLAPPED | SECURITY_IDENTIFICATION,
                    _winapi.NULL,
                )
            except OSError as err:
                if err.winerror != ERROR_PIPE_BUSY:
                    raise PipeError("app_not_running") from None
            left = self._left_ms()
            if not left:
                raise PipeError("timeout")
            try:
                _winapi.WaitNamedPipe(path, left)
            except OSError as err:
                gone = err.winerror == ERROR_FILE_NOT_FOUND
                raise PipeError("app_not_running" if gone else "timeout") from None

    def _finish(self, operation):
        """Wait for one read or write, but never longer than the deadline."""
        wait = _winapi.WaitForMultipleObjects([operation.event], False, self._left_ms())
        if wait != _winapi.WAIT_OBJECT_0:
            operation.cancel()
            operation.GetOverlappedResult(True)
            raise PipeError("timeout")
        return operation.GetOverlappedResult(True)[0]

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            operation, _ = _winapi.WriteFile(self.handle, view[: framing.CHUNK], overlapped=True)
            view = view[self._finish(operation) :]

    def read(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            part = min(size - len(data), framing.CHUNK)
            operation, _ = _winapi.ReadFile(self.handle, part, overlapped=True)
            count = self._finish(operation)
            data += operation.getbuffer()[:count]
        return bytes(data)

    def close(self) -> None:
        _winapi.CloseHandle(self.handle)


class _Socket(_Connection):
    def _open(self) -> "socket.socket":
        connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            connection.settimeout(max(0.001, self._left_ms() / 1000))
            connection.connect(security.address(pipe_name()))
        except (TimeoutError, BlockingIOError):
            connection.close()
            raise PipeError("timeout") from None
        except OSError:
            connection.close()
            raise PipeError("app_not_running") from None
        return connection

    def _in_time(self, operation, value):
        """One read or write, but never longer than the deadline."""
        left = self._left_ms() / 1000
        if not left:
            raise PipeError("timeout")
        self.handle.settimeout(left)
        try:
            return operation(value)
        except TimeoutError:
            raise PipeError("timeout") from None

    def write(self, data: bytes) -> None:
        view = memoryview(data)
        while view:
            view = view[self._in_time(self.handle.send, view[: framing.CHUNK]) :]

    def read(self, size: int) -> bytes:
        data = bytearray()
        while len(data) < size:
            part = self._in_time(self.handle.recv, min(size - len(data), framing.CHUNK))
            if not part:
                raise PipeError("app_not_running")
            data += part
        return bytes(data)

    def close(self) -> None:
        self.handle.close()


def _talk(body: bytes, timeout: float, before=None) -> bytes:
    pipe = (_NamedPipe if config.WINDOWS else _Socket)(time.monotonic() + timeout)
    try:
        if before:
            before(pipe)
        pipe.write(framing.HEADER.pack(len(body)) + body)
        (length,) = framing.HEADER.unpack(pipe.read(framing.HEADER.size))
        if length > MAX_OUT:
            raise PipeError("internal")
        return pipe.read(length)
    except OSError:  # the app closed or crashed
        raise PipeError("app_not_running") from None
    finally:
        pipe.close()


def exchange(body: bytes, timeout: float) -> bytes:
    """Send one message and return the reply. Raises only PipeError, within the timeout."""
    return _talk(body, timeout)


def ask_to_show(timeout: float = 2.0) -> bool:
    """Tell a running app to show its window. False when no app answers."""
    body = framing.encode({"type": "show"})
    try:
        reply = _talk(body, timeout, lambda pipe: security.allow_foreground(pipe.server_pid))
        answer = framing.decode(reply)
    except (PipeError, ValueError):
        return False
    return isinstance(answer, dict) and answer.get("ok") is True
