"""The app's side of the named pipe. Everything here runs on the Qt thread, except the engine."""

import logging
from collections.abc import Callable
from concurrent.futures import Future
from functools import partial

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from tezload import config
from tezload.ipc import framing
from tezload.ipc.pipe_client import ask_to_show, pipe_name, security
from tezload.ipc.protocol import MAX_OUT, ProtocolError, failure, success, validate_request

__all__ = ["PipeServer", "ask_to_show", "pipe_name"]

log = logging.getLogger(__name__)

INTERNAL = "Something went wrong in the app."


class _Client:
    def __init__(self, socket: QLocalSocket, timer: QTimer):
        self.socket = socket
        self.timer = timer
        self.buffer = framing.FrameBuffer()
        self.running = 0
        self.refused = False  # sent a bad length, so its next bytes mean nothing
        self.closed = False


class PipeServer(QObject):
    show_requested = Signal()
    _answered = Signal(object, object, object)  # client, request id, future

    MAX_CLIENTS = 100
    MAX_RUNNING = 32  # requests at the same time for one client
    READ_BUFFER = 1024 * 1024
    MAX_UNSENT = 16 * 1024 * 1024
    IDLE_MS = 30_000

    def __init__(self, handle: Callable[[dict], Future], parent: QObject | None = None):
        super().__init__(parent)
        self._handle = handle
        self._clients: set[_Client] = set()
        self._server = QLocalServer(self)
        self._server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self._server.newConnection.connect(self._accept)
        # Futures finish on the engine thread. A queued signal brings them back to this one.
        self._answered.connect(self._on_answered, Qt.ConnectionType.QueuedConnection)

    def start(self) -> bool:
        """False when the name is taken. Qt alone would quietly share it with the other program."""
        name = pipe_name()
        try:
            # Held until Qt listens too, so nobody can take the name in between.
            with security.reserve_pipe(name):
                return self._server.listen(name if config.WINDOWS else security.address(name))
        except OSError:
            return False

    def stop(self) -> None:
        self._server.close()
        for client in list(self._clients):
            self._drop(client)

    # --- clients ---

    def _accept(self) -> None:
        while (socket := self._server.nextPendingConnection()) is not None:
            if len(self._clients) >= self.MAX_CLIENTS:
                socket.abort()
                socket.deleteLater()
                continue
            socket.setReadBufferSize(self.READ_BUFFER)
            client = _Client(socket, QTimer(socket, singleShot=True))
            self._clients.add(client)
            client.timer.timeout.connect(partial(self._on_idle, client))
            client.timer.start(self.IDLE_MS)
            socket.readyRead.connect(partial(self._read, client))
            socket.disconnected.connect(partial(self._drop, client))
            self._read(client)

    def _drop(self, client: _Client) -> None:
        if client.closed:
            return
        client.closed = True
        self._clients.discard(client)
        client.timer.stop()
        client.socket.abort()
        client.socket.deleteLater()

    def _on_idle(self, client: _Client) -> None:
        if client.running and not client.refused:
            client.timer.start(self.IDLE_MS)
        else:
            self._drop(client)

    # --- messages ---

    def _read(self, client: _Client) -> None:
        # At the limit we stop reading. The pipe then fills up and the client has to wait.
        while not client.closed and client.running < self.MAX_RUNNING:
            try:
                body = None if client.refused else client.buffer.next()
            except framing.TooLarge:
                client.refused = True
                self._send(client, failure("", "too_large", "The message is too large."))
                # Closing now could destroy the reply before the client has read it.
                client.timer.start(min(self.IDLE_MS, 2000))
                continue
            if body is not None:
                client.timer.start(self.IDLE_MS)
                self._on_message(client, body)
                continue
            if not client.socket.bytesAvailable():
                return
            data = client.socket.readAll().data()
            if not client.refused:
                client.buffer.feed(data)

    def _on_message(self, client: _Client, body: bytes) -> None:
        msg = None
        try:
            msg = framing.decode(body)
            if isinstance(msg, dict) and msg.get("type") == "show":
                self._send(client, success(framing.request_id(msg)))
                self.show_requested.emit()
                return
            validate_request(msg)
        except ProtocolError as err:
            self._send(client, failure(framing.request_id(msg), err.code, err.message))
            return
        except ValueError:
            self._send(client, failure("", "bad_request", "The message is not valid JSON."))
            return
        try:
            future = self._handle(msg)
            client.running += 1
            future.add_done_callback(partial(self._on_done, client, msg["id"]))
        except Exception as err:
            self._fail(client, msg["id"], err)

    def _on_done(self, client: _Client, request_id: str, future: Future) -> None:
        """Runs on the engine thread."""
        try:
            self._answered.emit(client, request_id, future)
        except RuntimeError:  # the app is closing and this object is already gone
            pass

    def _on_answered(self, client: _Client, request_id: str, future: Future) -> None:
        client.running -= 1
        if client.closed:
            return
        try:
            reply = future.result()
            if not isinstance(reply, dict):
                raise TypeError("the reply is not a dict")
            self._send(client, reply)
        except Exception as err:
            self._fail(client, request_id, err)
        self._read(client)  # there may be messages that had to wait

    def _fail(self, client: _Client, request_id: str, err: Exception) -> None:
        log.error("browser request failed: %s", type(err).__name__)  # never the text
        self._send(client, failure(request_id, "internal", INTERNAL))

    def _send(self, client: _Client, reply: dict) -> None:
        if client.closed:
            return
        body = framing.encode(reply)
        if len(body) > MAX_OUT:
            reply = failure(framing.request_id(reply), "too_large", "The answer is too large.")
            body = framing.encode(reply)
        client.socket.write(framing.HEADER.pack(len(body)) + body)
        client.timer.start(self.IDLE_MS)
        if client.socket.bytesToWrite() > self.MAX_UNSENT:
            self._drop(client)  # it does not read its answers
