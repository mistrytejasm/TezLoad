"""Owns all downloads. Lives on the engine's event loop and tells the UI what happens."""

import asyncio
import copy
import datetime as dt
import logging
import traceback
from collections.abc import Callable
from contextlib import asynccontextmanager
from pathlib import Path

from tezload.core import events as ev
from tezload.core.limiter import TokenBucket
from tezload.core.models import (
    ACTIVE,
    MAIN_QUEUE,
    Credentials,
    Download,
    ErrorCode,
    Kind,
    RequestContext,
    Status,
    can_change,
)
from tezload.engine import ftp_task, http_task
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError, FileChanged
from tezload.engine.files import parse_checksum
from tezload.engine.net import origin, split_login
from tezload.engine.transfer import Env, discard_part
from tezload.ipc.protocol import ProtocolError, check_url
from tezload.storage.repositories import DownloadStore

log = logging.getLogger(__name__)


def kind_of(url: str) -> Kind:
    return Kind.FTP if url.lower().startswith(("ftp:", "ftps:")) else Kind.HTTP


def _now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def checked_url(url: str) -> tuple[str, Credentials | None]:
    try:
        return split_login(check_url(url))
    except ProtocolError as err:
        raise DownloadError(ErrorCode.UNSUPPORTED, err.message) from err


class DownloadManager:
    def __init__(
        self,
        store: DownloadStore,
        emit: Callable[[ev.Event], None],
        config: EngineConfig | None = None,
        find_login: Callable[[str], Credentials | None] | None = None,
    ):
        self.store = store
        self.emit = emit
        self.config = config or EngineConfig()
        self.find_login = find_login or (lambda origin: None)
        self.limit = TokenBucket()
        self.items: dict[int, Download] = {item.id: item for item in store.all()}
        self._contexts: dict[int, RequestContext] = {}  # memory only
        self._buckets: dict[int, TokenBucket] = {}
        self._jobs: dict[int, asyncio.Task] = {}
        self._untouchable: set[int] = set()
        self._told: dict[int, str] = {}  # the file names that the UI knows
        self.held: set[int] = set()  # browser downloads that wait for the user's answer
        self.on_end: Callable[[Download], None] = lambda item: None  # a job has ended
        self._locks: dict[int, asyncio.Lock] = {}  # one command at a time for each download
        for item in self.items.values():
            if item.status in ACTIVE:  # the app was closed or crashed while it was running
                self._set_status(item, Status.PAUSED)

    # ---- commands ----

    async def handle(self, command: ev.Command) -> None:
        """Run a command from the UI. Problems come back as an event, not an exception."""
        item_id = getattr(command, "download_id", None)
        try:
            match command:
                case ev.AddDownload():
                    await self.add(command.download, command.context, command.start_now)
                case ev.PauseDownload():
                    await self.pause(item_id)
                case ev.ResumeDownload():
                    await self.resume(item_id)
                case ev.RestartDownload():
                    await self.restart(item_id)
                case ev.RemoveDownload():
                    await self.remove(item_id, command.delete_file)
                case ev.RefreshLink():
                    await self.refresh_link(item_id, command.url)
                case ev.SetSpeedLimit():
                    self.set_speed_limit(command.bytes_per_second, item_id)
        except KeyError:
            log.info("Command for a download that no longer exists")
        except DownloadError as err:
            if item := self.items.get(item_id):
                if isinstance(err, FileChanged):
                    self.emit(ev.FileChangedOnServer(item.id))
                self.emit(ev.StatusChanged(item.id, item.status, err.code, err.message))
            else:
                raise

    async def add(
        self,
        item: Download,
        context: RequestContext | None = None,
        start_now: bool = True,
        hold: bool = False,
    ) -> int:
        """`hold` keeps it out of its queue until the user has answered."""
        context = context or RequestContext()
        item.url, login = checked_url(item.url)
        context.credentials = context.credentials or login
        if item.checksum:
            try:
                item.checksum = ":".join(parse_checksum(item.checksum))
            except ValueError as err:
                raise DownloadError(ErrorCode.CHECKSUM, str(err)) from err
        item.save_dir = str(Path(item.save_dir).absolute())
        if item.kind is not Kind.MEDIA:
            item.kind = kind_of(item.url)
        item.queue_id = item.queue_id or MAIN_QUEUE
        if item.queue_order is None:
            item.queue_order = self.last_order(item.queue_id) + 1
        if item.status is not Status.COMPLETED:  # imported history stays completed
            item.status = Status.QUEUED
        referrer = context.referrer or item.referrer
        item.referrer = context.referrer = split_login(referrer)[0] if referrer else None
        item.created_at = item.created_at or _now()
        self.store.add(item, context.private)
        self.items[item.id] = item
        self._contexts[item.id] = context
        self._told[item.id] = item.file_name
        if hold:
            self.held.add(item.id)
        self.emit(ev.DownloadAdded(copy.deepcopy(item)))
        if start_now:
            self._start(item)
        return item.id

    def last_order(self, queue_id: int) -> int:
        orders = (i.queue_order for i in self.items.values() if i.queue_id == queue_id)
        return max((o for o in orders if o is not None), default=0)

    def is_running(self, item_id: int) -> bool:
        job = self._jobs.get(item_id)
        return job is not None and not job.done()

    def start(self, item: Download) -> None:
        """Used by the queues. Does nothing if it is already running."""
        self._start(item)

    def requeue(self, item_id: int) -> None:
        """Put a paused download back to waiting for its queue."""
        item = self.items.get(item_id)
        if item and item.status is Status.PAUSED and not self.is_running(item_id):
            self._set_status(item, Status.QUEUED)

    def env_for(self, url: str, context: RequestContext, login: Credentials | None = None) -> Env:
        """For checking a link that is not in the list."""
        context = RequestContext(
            context.referrer, context.user_agent, context.cookies, context.credentials or login
        )
        return self._env(None, url, context)

    def _discard(self, item: Download) -> None:
        if item.kind is Kind.MEDIA:
            from tezload.media import media_task

            media_task.discard(item)
        else:
            discard_part(item)

    def changed(self, item: Download) -> None:
        """Save an edited download and tell the UI."""
        self.store.update(item)
        self._tell(item)

    def _tell(self, item: Download) -> None:
        self._told[item.id] = item.file_name
        self.emit(ev.DownloadChanged(copy.deepcopy(item)))

    def _lock(self, item_id: int) -> asyncio.Lock:
        return self._locks.setdefault(item_id, asyncio.Lock())

    @asynccontextmanager
    async def hands_off(self, item_id: int):
        """While this is open, nothing can start, stop or remove the download."""
        async with self._lock(item_id):
            self._untouchable.add(item_id)
            try:
                yield
            finally:
                self._untouchable.discard(item_id)

    def can_start(self, item_id: int) -> bool:
        busy = item_id in self.held or item_id in self._untouchable
        return not busy and not self.is_running(item_id)

    async def pause(self, item_id: int) -> None:
        async with self._lock(item_id):
            await self._stop(item_id)

    async def _stop(self, item_id: int) -> None:
        item = self.items[item_id]
        job = self._jobs.get(item_id)
        if job and not job.done():
            job.cancel()
            await asyncio.wait({job})
        if item.status is Status.QUEUED:  # also when the job had not begun yet
            self._set_status(item, Status.PAUSED)

    async def resume(self, item_id: int) -> None:
        async with self._lock(item_id):
            item = self.items[item_id]
            job = self._jobs.get(item_id)
            if job and item.status in (Status.PAUSED, Status.FAILED):
                await asyncio.wait({job})  # it is just ending
            if item.status is not Status.COMPLETED:
                self._start(item)

    async def restart(self, item_id: int) -> None:
        """Throw the old bytes away and begin again."""
        async with self._lock(item_id):
            item = self.items[item_id]
            await self._stop(item_id)
            self._discard(item)
            item.segments, item.done_bytes, item.total_bytes = [], 0, None
            item.etag = item.last_modified = item.completed_at = None
            item.resumable = False
            self._start(item)

    async def remove(self, item_id: int, delete_file: bool = False) -> None:
        async with self._lock(item_id):
            item = self.items[item_id]
            await self._stop(item_id)
            self._discard(item)
            if delete_file and item.status is Status.COMPLETED:
                try:
                    (Path(item.save_dir) / item.file_name).unlink(missing_ok=True)
                except OSError as err:
                    raise DownloadError(
                        ErrorCode.DISK_ERROR, "The file is in use and could not be deleted"
                    ) from err
            self.store.remove(item_id)
            for table in (self.items, self._contexts, self._buckets, self._locks, self._told):
                table.pop(item_id, None)
            self.held.discard(item_id)
        self.emit(ev.DownloadRemoved(item_id))

    async def refresh_link(self, item_id: int, url: str) -> None:
        """Replace an expired link, but only when the new one leads to the same file."""
        item = self.items[item_id]
        url, login = checked_url(url)
        if kind_of(url) is not item.kind:
            raise FileChanged("The new link is a different type of link")
        await self.pause(item_id)
        if item.status is Status.COMPLETED:
            return
        old = self._context(item)
        context = RequestContext(old.referrer, old.user_agent, old.cookies, login)
        if login is None and origin(url) == origin(item.url):
            context.credentials = old.credentials
        env = self._env(item, url, context)
        if item.segments:
            if item.kind is Kind.FTP:
                found = await ftp_task.probe_ftp(url, env.context, env)
                ftp_task.check_same_ftp_file(item, found)
            else:
                found = await http_task.probe_link(url, env.context, env)
                http_task.check_same_file(item, found)
        # The check above can take long, so other commands were allowed during it.
        async with self._lock(item_id):
            if self.items[item_id].status is Status.COMPLETED:
                return
            await self._stop(item_id)
            if item.status is Status.COMPLETED:
                return
            item.url, item.final_url = url, None
            self._contexts[item_id] = context
            self._start(item)

    def set_speed_limit(self, rate: int | None, item_id: int | None = None) -> None:
        if item_id is None:
            self.limit.set_rate(rate)
            return
        item = self.items[item_id]
        item.speed_limit = rate or None
        self._bucket(item).set_rate(rate)
        self.store.update(item)

    async def wait(self, item_id: int) -> Status:
        """Wait until the download is no longer running."""
        while job := self._jobs.get(item_id):
            await asyncio.wait({job})
        return self.items[item_id].status

    async def close(self) -> None:
        for item_id in list(self._jobs):
            await self.pause(item_id)
        for item in self.items.values():
            if item.private and item.temp_path:  # nobody could ever continue it
                try:
                    self._discard(item)
                except DownloadError:
                    log.info("An unfinished private file could not be deleted")

    # ---- inside ----

    def _context(self, item: Download) -> RequestContext:
        return self._contexts.setdefault(item.id, RequestContext(referrer=item.referrer))

    def _bucket(self, item: Download) -> TokenBucket:
        return self._buckets.setdefault(item.id, TokenBucket(item.speed_limit))

    def _env(self, item: Download | None, url: str, context: RequestContext) -> Env:
        login = context.credentials or self.find_login(origin(url))
        proxy = self.config.proxy
        return Env(
            config=self.config,
            store=self.store,
            emit=self.emit,
            set_status=self._set_status,
            buckets=(self._bucket(item), self.limit) if item else (),
            context=RequestContext(context.referrer, context.user_agent, context.cookies, login),
            proxy_login=self.find_login(origin(split_login(proxy)[0])) if proxy else None,
        )

    def _start(self, item: Download) -> None:
        job = self._jobs.get(item.id)
        if (job and not job.done()) or item.id in self._untouchable:
            return
        if item.status is not Status.QUEUED:
            self._set_status(item, Status.QUEUED)
        job = asyncio.get_running_loop().create_task(self._run(item))
        self._jobs[item.id] = job
        self.held.discard(item.id)
        job.add_done_callback(lambda done: self._forget(item, done))

    def _forget(self, item: Download, job: asyncio.Task) -> None:
        if self._jobs.get(item.id) is job:
            del self._jobs[item.id]
            self.on_end(item)

    @staticmethod
    def _transfer_type(kind: Kind):
        if kind is Kind.MEDIA:
            from tezload.media.media_task import MediaTransfer

            return MediaTransfer
        return {Kind.HTTP: http_task.HttpTransfer, Kind.FTP: ftp_task.FtpTransfer}[kind]

    async def _run(self, item: Download) -> None:
        try:
            env = self._env(item, item.url, self._context(item))
            await self._transfer_type(item.kind)(item, env).run()
        except asyncio.CancelledError:
            if item.status is not Status.COMPLETED:
                self._set_status(item, Status.PAUSED)
        except DownloadError as err:
            self._set_status(item, Status.FAILED, err.code, err.message)
            if isinstance(err, FileChanged):
                self.emit(ev.FileChangedOnServer(item.id))
        except Exception as err:
            # The error text could contain a URL, so only its type and place are logged.
            place = "".join(traceback.format_tb(err.__traceback__))
            log.error("Unexpected %s\n%s", type(err).__name__, place)
            self._set_status(item, Status.FAILED, ErrorCode.INTERNAL, "Something went wrong")

    def _set_status(
        self,
        item: Download,
        status: Status,
        code: ErrorCode | None = None,
        text: str | None = None,
    ) -> None:
        if not can_change(item.status, status):
            raise RuntimeError(f"Cannot go from {item.status} to {status}")
        if self._told.get(item.id) != item.file_name:  # the server or the disk gave another name
            self._tell(item)
        item.status, item.error_code, item.error_text = status, code, text
        if status is Status.COMPLETED:
            item.completed_at = _now()
        self.store.update(item)
        self.emit(ev.StatusChanged(item.id, status, code, text))
