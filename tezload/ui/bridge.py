"""Connects the engine thread to the UI thread, in both directions."""

import contextlib
import logging
from collections.abc import Callable
from concurrent.futures import CancelledError, Future, ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QObject, Qt, Signal, Slot
from shiboken6 import isValid

from tezload.core.models import ErrorCode
from tezload.ui.i18n import tr, tr_error

log = logging.getLogger(__name__)


def readable(err: BaseException) -> str:
    """A text for the user. Unknown errors are not shown, because they can contain a link."""
    if getattr(err, "code", None) == ErrorCode.PROTECTED:
        return tr("error.protected")
    if message := getattr(err, "message", None):
        return tr_error(str(message))
    if isinstance(err, OSError) and err.strerror:
        return tr("error.file", reason=err.strerror)
    return tr("error.unknown")


@dataclass(slots=True)
class _Request:
    then: Callable[[Any], None] | None
    fail: Callable[[BaseException], None] | None
    owner: QObject | None


class Bridge(QObject):
    event = Signal(object)  # every engine event, on the UI thread
    failed = Signal(str)  # a readable text, for calls that have no own error handler
    _done = Signal(object, object)

    def __init__(self, service=None, parent: QObject | None = None):
        super().__init__(parent)
        self.service = service
        self._pool = ThreadPoolExecutor(2, thread_name_prefix="ui-helper")
        # Queued, so an answer never arrives before call() has returned.
        self._done.connect(self._finish, Qt.ConnectionType.QueuedConnection)

    def emit_event(self, event) -> None:
        """Given to the engine. Runs on the engine thread."""
        with contextlib.suppress(RuntimeError):  # the window is already gone
            self.event.emit(event)

    def call(self, name: str, *args, then=None, fail=None, owner=None) -> Future:
        """Ask the engine. `then(result)` or `fail(error)` runs on the UI thread.

        Nothing runs after `owner` (usually a dialog) was closed, or after the future was cancelled.
        """
        try:
            future = self.service.call(name, *args)
        except Exception as err:
            future = Future()
            future.set_exception(err)
        return self._watch(future, _Request(then, fail, owner))

    def run(self, work: Callable, *args, then=None, fail=None, owner=None) -> Future:
        """Run a blocking function, such as reading a file, outside the UI thread."""
        return self._watch(self._pool.submit(work, *args), _Request(then, fail, owner))

    def close(self) -> None:
        self._pool.shutdown(wait=True)

    def _watch(self, future: Future, request: _Request) -> Future:
        def done(finished: Future) -> None:
            with contextlib.suppress(RuntimeError):
                self._done.emit(request, finished)

        future.add_done_callback(done)
        return future

    @Slot(object, object)
    def _finish(self, request: _Request, future: Future) -> None:
        if request.owner is not None and not isValid(request.owner):
            return
        if future.cancelled():
            return
        err = future.exception()
        if err is None:
            if request.then:
                request.then(future.result())
            return
        if isinstance(err, CancelledError):
            return
        if not hasattr(err, "message"):
            log.error("Unexpected %s in a call", type(err).__name__)
        if request.fail:
            request.fail(err)
        else:
            self.failed.emit(readable(err))
