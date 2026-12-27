"""What HTTP and FTP downloads share: the part file, safe saving, progress and finishing."""

import asyncio
import shutil
import threading
import time
from collections import deque
from collections.abc import Callable, Coroutine, Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol
from urllib.parse import quote

from tezload.core.events import Event, ProgressChanged, ResumeUnavailable
from tezload.core.models import (
    Credentials,
    Download,
    ErrorCode,
    RequestContext,
    SegmentState,
    Status,
)
from tezload.engine import files
from tezload.engine.config import EngineConfig
from tezload.engine.errors import DownloadError
from tezload.engine.segments import SegmentMap


class Store(Protocol):
    def update(self, item: Download) -> None: ...
    def save_progress(self, item_id: int, done: int, segments: Iterable[SegmentState]) -> None: ...


class Bucket(Protocol):
    rate: int | None

    async def take(self, count: int) -> None: ...


@dataclass
class Env:
    """Everything a transfer needs from the manager."""

    config: EngineConfig
    store: Store
    emit: Callable[[Event], None]
    set_status: Callable[[Download, Status], None]
    buckets: tuple[Bucket, ...] = ()
    context: RequestContext = field(default_factory=RequestContext)
    proxy_login: Credentials | None = None

    @property
    def proxy_url(self) -> str | None:
        """The proxy with its saved login, for programs that need it in one text."""
        proxy, login = self.config.proxy, self.proxy_login
        if not proxy or not login or "@" in proxy:
            return proxy
        scheme, _, rest = proxy.partition("://")
        pair = f"{quote(login.username, safe='')}:{quote(login.password, safe='')}"
        return f"{scheme}://{pair}@{rest}"


class SpeedMeter:
    """Average speed over the last few seconds."""

    def __init__(self, seconds: float = 3.0):
        self.seconds = seconds
        self.points: deque[tuple[float, int]] = deque()

    def update(self, done: int) -> float:
        now = time.monotonic()
        if self.points and done < self.points[-1][1]:
            self.points.clear()  # started again from zero
        self.points.append((now, done))
        while len(self.points) > 2 and now - self.points[0][0] > self.seconds:
            self.points.popleft()
        then, before = self.points[0]
        return (done - before) / (now - then) if now > then else 0.0


class Transfer:
    def __init__(self, download: Download, env: Env):
        self.download = download
        self.env = env
        self.map: SegmentMap | None = None  # None when resuming is not possible
        self.stream_bytes = 0  # used instead of the map in that case
        self.file: files.PartFile | None = None
        self.connections = 0
        self.sleeping: set[asyncio.Task] = set()  # connections that wait before a retry
        self.meter = SpeedMeter()

    @property
    def done_bytes(self) -> int:
        return self.map.done_bytes if self.map else self.stream_bytes

    # ---- starting ----

    def restore(self) -> bool:
        """Load saved progress. False means that the download must start from zero."""
        item = self.download
        if item.temp_path and not files.drive_ready(Path(item.save_dir)):
            # Starting again now would throw the saved progress away.
            raise DownloadError(ErrorCode.DISK_ERROR, "The drive of this download is not connected")
        if not (item.resumable and item.segments and item.temp_path and item.total_bytes):
            return False
        path = Path(item.temp_path)
        try:
            if path.stat().st_size != item.total_bytes:
                return False
            self.map = SegmentMap.restore(
                item.total_bytes, item.segments, self.env.config.min_split
            )
        except (FileNotFoundError, ValueError):
            return False
        except OSError as err:
            raise files.disk_error(err) from err
        return True

    def start_fresh(
        self,
        name: str,
        size: int | None,
        resumable: bool,
        etag: str | None = None,
        modified: str | None = None,
        connections: int = 1,
    ) -> None:
        """Forget old progress, check the disk space and reserve a file."""
        item = self.download
        folder = Path(item.save_dir)
        discard_part(item)
        self.map = None
        self.stream_bytes = 0
        if item.private:
            item.file_name = files.clean_name(item.file_name or name)
            part = files.reserve_private(folder)
        else:
            item.file_name, part = files.reserve(folder, item.file_name or name, item.overwrite)
        item.temp_path = str(part)
        item.total_bytes, item.done_bytes, item.segments = size, 0, []
        item.resumable = resumable and bool(size)
        item.etag, item.last_modified = etag, modified
        if size and shutil.disk_usage(folder).free < size:
            discard_part(item)
            self.env.store.update(item)
            raise DownloadError(ErrorCode.DISK_FULL, "There is not enough free disk space")
        if item.resumable:
            self.map = SegmentMap(size, connections, self.env.config.min_split)
            item.segments = self.map.states()
        self.env.store.update(item)
        if size != 0 and not item.resumable:
            self.env.emit(ResumeUnavailable(item.id))

    def open_file(self) -> None:
        self.file = files.PartFile(Path(self.download.temp_path))
        if self.map and self.file.size != self.map.size:
            self.file.set_size(self.map.size)

    # ---- running ----

    async def run_workers(self, workers: list[Coroutine]) -> None:
        """Run the connections, saving once a second. Always saves and closes at the end."""
        try:
            self.open_file()
        except BaseException:
            for work in workers:
                work.close()
            raise
        try:
            async with asyncio.TaskGroup() as group:
                keeper = group.create_task(self._housekeeping())
                tasks = [group.create_task(work) for work in workers]
                waiting = set(tasks)
                while waiting:
                    _, waiting = await asyncio.wait(waiting, return_when=asyncio.FIRST_COMPLETED)
                    if self.map and self.map.done:
                        # Every byte is here, so nobody needs to wait for a retry any more.
                        # Connections that wait for the speed limit must still finish waiting.
                        for task in self.sleeping:
                            task.cancel()
                keeper.cancel()
        except BaseExceptionGroup as many:
            raise _most_important(many) from many
        finally:
            try:
                await self.save()
            finally:
                self.file.close()

    async def _housekeeping(self) -> None:
        cfg = self.env.config
        next_save = time.monotonic() + cfg.save_interval
        while True:
            self.report()
            await asyncio.sleep(min(cfg.progress_interval, cfg.save_interval))
            if time.monotonic() >= next_save:
                await self.save()
                next_save = time.monotonic() + cfg.save_interval

    async def save(self) -> None:
        """Copy the positions, flush the file, THEN store the copies. The order matters:
        after a crash the database may be behind the file, but never ahead of it."""
        states = self.map.states() if self.map else []
        done = self.done_bytes
        if not await asyncio.to_thread(self.file.sync):
            return
        self.download.segments = states
        self.download.done_bytes = done
        self.env.store.save_progress(self.download.id, done, states)

    def report(self) -> None:
        done, total = self.done_bytes, self.download.total_bytes
        speed = self.meter.update(done)
        eta = (total - done) / speed if total and speed > 0 else None
        states = tuple(self.map.states()) if self.map else ()
        self.env.emit(
            ProgressChanged(self.download.id, done, total, speed, eta, self.connections, states)
        )

    async def throttle(self, count: int) -> None:
        for bucket in self.env.buckets:
            await bucket.take(count)

    # ---- finishing ----

    async def finish(self) -> None:
        item = self.download
        part = Path(item.temp_path)
        try:
            size = part.stat().st_size
        except OSError as err:
            raise files.disk_error(err) from err
        if self.map and not self.map.done or item.total_bytes not in (None, size):
            raise DownloadError(ErrorCode.NETWORK, "The finished file has the wrong size")
        await self._check_hash(part)
        # Never stopped halfway, so the file cannot be renamed without being recorded.
        await run_to_end(self._move(part, size))

    async def _move(self, part: Path, size: int) -> None:
        item = self.download
        final = await asyncio.to_thread(
            files.move_to_final, part, Path(item.save_dir), item.file_name, item.overwrite
        )
        files.mark_from_internet(final)
        item.file_name = final.name
        item.total_bytes = item.done_bytes = size
        item.temp_path = None
        item.segments = []
        self.env.set_status(item, Status.COMPLETED)

    async def _check_hash(self, part: Path) -> None:
        if not self.download.checksum:
            return
        try:
            kind, wanted = files.parse_checksum(self.download.checksum)
        except ValueError as err:
            raise DownloadError(ErrorCode.CHECKSUM, str(err)) from err
        stop = threading.Event()
        try:
            actual = await run_to_end(
                asyncio.to_thread(files.file_hash, part, kind, stop), stop.set
            )
        except OSError as err:
            raise files.disk_error(err) from err
        if actual != wanted:
            raise DownloadError(
                ErrorCode.CHECKSUM,
                "The checksum does not match, so the file is damaged or is a different file",
            )


async def wait_until_done(task: asyncio.Future) -> None:
    """Keep waiting even when cancelled again. The caller must already be stopping."""
    while not task.done():
        try:
            await asyncio.wait({task})
        except asyncio.CancelledError:
            continue


async def run_to_end(work: Coroutine, on_cancel: Callable[[], None] = lambda: None):
    """When the caller is cancelled, still wait until `work` has ended. Threads cannot be
    cancelled, and a forgotten one could keep using a file that we want to move or delete."""
    task = asyncio.ensure_future(work)
    try:
        return await asyncio.shield(task)
    except asyncio.CancelledError:
        on_cancel()
        await wait_until_done(task)
        if not task.cancelled() and (problem := task.exception()):
            raise problem from None
        raise


def discard_part(item: Download) -> None:
    """Delete our own unfinished file, and nothing else."""
    if item.temp_path and item.temp_path.endswith(files.PART):
        try:
            Path(item.temp_path).unlink(missing_ok=True)
        except OSError as err:
            raise files.disk_error(err) from err
    item.temp_path = None


def _most_important(group: BaseExceptionGroup) -> BaseException:
    """Several connections can fail together. Tell the user the reason that matters most."""
    flat: list[BaseException] = []

    def collect(error):
        if isinstance(error, BaseExceptionGroup):
            for inner in error.exceptions:
                collect(inner)
        else:
            flat.append(error)

    collect(group)
    order = {ErrorCode.FILE_CHANGED: 0, ErrorCode.DISK_FULL: 1, ErrorCode.DISK_ERROR: 2}
    return min(flat, key=lambda e: order.get(getattr(e, "code", None), 3))
