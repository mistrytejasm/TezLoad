"""Runs the engine on its own thread. The UI talks only to this class."""

import asyncio
import inspect
import threading
from collections.abc import Callable
from concurrent.futures import Future

from tezload import config
from tezload.core.api import Api
from tezload.core.engine import Engine
from tezload.core.events import Event
from tezload.core.instance import InstanceLock
from tezload.storage.db import open_database

_NAMES = frozenset(n for n, f in vars(Api).items() if inspect.iscoroutinefunction(f))


class EngineService:
    def __init__(self, emit: Callable[[Event], None], **engine_options):
        self._emit = emit
        self._options = engine_options
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._stop: asyncio.Event | None = None
        self._engine: Engine | None = None
        self._thread = threading.Thread(target=self._main, name="engine", daemon=True)

    def start(self) -> None:
        """Raises AlreadyRunning, or the database error, on the calling thread."""
        self._thread.start()
        self._ready.wait()
        if self._error:
            raise self._error

    def stop(self) -> None:
        """Pause everything, save, and wait for the thread to end."""
        if self._loop and self._thread.is_alive():
            try:
                self._loop.call_soon_threadsafe(self._stop.set)
            except RuntimeError:
                pass  # it has just ended by itself
            self._thread.join()

    def call(self, name: str, *args, **kwargs) -> Future:
        if name not in _NAMES:
            raise ValueError(f"Unknown call: {name}")
        return self._submit(lambda: getattr(self._engine, name)(*args, **kwargs))

    def browser_request(self, msg: dict) -> Future:
        return self._submit(lambda: self._engine.browser.handle(msg))

    def _submit(self, make) -> Future:
        async def work():
            return await make()

        coroutine = work()
        try:
            return asyncio.run_coroutine_threadsafe(coroutine, self._loop)
        except RuntimeError as err:  # the loop is closed
            coroutine.close()
            failed: Future = Future()
            failed.set_exception(err)
            return failed

    def _main(self) -> None:
        try:
            with InstanceLock(config.data_dir() / "engine.lock"):
                asyncio.run(self._run())
        except BaseException as err:
            self._error = err
            self._ready.set()

    async def _run(self) -> None:
        db = open_database(config.database_path())
        try:
            self._loop, self._stop = asyncio.get_running_loop(), asyncio.Event()
            self._engine = Engine(db, self._emit, **self._options)
            self._engine.run_clock()
            self._ready.set()
            await self._stop.wait()
            await self._engine.close()
        finally:
            db.close()
