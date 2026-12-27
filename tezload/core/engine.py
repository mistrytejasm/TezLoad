"""The whole engine behind one object. Implements core/api.py. Lives on the engine thread."""

import asyncio
import copy
import dataclasses
import logging
import os
import sqlite3
from collections.abc import Callable
from pathlib import Path

from tezload import config
from tezload.core import events as ev
from tezload.core import power, scan, startup, transfer_list
from tezload.core.api import Snapshot
from tezload.core.browser import BrowserRequests
from tezload.core.categories import DEFAULTS, clean_extensions, find_category, folder_of
from tezload.core.manager import DownloadManager, checked_url, kind_of
from tezload.core.models import (
    MAIN_QUEUE,
    AfterAction,
    Category,
    Credentials,
    Download,
    DuplicateInfo,
    ErrorCode,
    GrabOptions,
    Kind,
    LinkInfo,
    MediaInfo,
    MediaOptions,
    OnDuplicate,
    Queue,
    RequestContext,
    Settings,
    Status,
    ToolStatus,
)
from tezload.core.network import NetworkMeter
from tezload.core.queues import QueueRunner
from tezload.core.scheduler import Scheduler, check_schedule
from tezload.engine import files, ftp_task, http_task
from tezload.engine.errors import DownloadError
from tezload.engine.net import name_from, origin, split_login
from tezload.engine.transfer import run_to_end
from tezload.storage import logins
from tezload.storage.organising import CategoryStore, QueueStore, SettingsStore
from tezload.storage.repositories import DownloadStore

log = logging.getLogger(__name__)
COUNTDOWN = 60


def _refuse(text: str) -> DownloadError:
    return DownloadError(ErrorCode.UNSUPPORTED, text)


class Engine:
    def __init__(
        self,
        db: sqlite3.Connection,
        emit: Callable[[ev.Event], None],
        scheduler: Scheduler | None = None,
        find_login: Callable[[str], Credentials | None] = logins.find_login,
        run_power: Callable[[AfterAction], None] | None = None,
    ):
        self._emit = emit
        self.speeds: dict[int, float] = {}
        self.categories = CategoryStore(db)
        self.queue_store = QueueStore(db)
        self.settings_store = SettingsStore(db)
        first_run = db.execute("SELECT count(*) FROM settings").fetchone()[0] == 0
        self.settings = self.settings_store.load()
        self.settings.download_dir = self.settings.download_dir or str(
            config.default_download_dir()
        )
        if first_run:
            for category in DEFAULTS:
                self.categories.save(copy.deepcopy(category))
            self.settings_store.save(self.settings)
        self.manager = DownloadManager(DownloadStore(db), self.emit, find_login=find_login)
        self.manager.on_end = self._job_ended
        self.queues = QueueRunner(self.manager, self._queue_finished)
        self.queues.queues = {q.id: q for q in self.queue_store.all()}
        self.scheduler = scheduler or Scheduler()
        self.browser = BrowserRequests(self)
        self.run_power = run_power or (lambda action: power.run(action))
        self.tick = 1.0  # seconds between countdown steps
        self._after: AfterAction | None = None
        self._countdown: asyncio.Task | None = None
        self._clock: asyncio.Task | None = None
        self._tasks: set[asyncio.Task] = set()
        self._grabs: dict[int, asyncio.Task] = {}
        self._last_grab = 0
        self._apply_settings()

    def emit(self, event: ev.Event) -> None:
        if isinstance(event, ev.ProgressChanged):
            self.speeds[event.download_id] = event.speed
        elif isinstance(event, ev.StatusChanged) and event.status is Status.COMPLETED:
            self._completed(event.download_id)
        self._emit(event)

    # ---- life ----

    def run_clock(self) -> None:
        from tezload.media.process import clean_leftovers

        # A crash during a video can leave a cookie file behind.
        self._background(clean_leftovers())
        self._background(self._clean_private_leftovers())
        if self.settings.start_with_windows:  # lost after installing the app again
            self._background(self._renew_startup())
        self._clock = asyncio.create_task(self._watch_schedules())
        self._background(self._watch_network())

    async def _watch_network(self) -> None:
        meter, last = NetworkMeter(), None
        while (speed := meter.update()) is not None:
            if speed != last:
                last = speed
                self.emit(ev.NetworkSpeed(speed))
            await asyncio.sleep(1)

    async def _watch_schedules(self) -> None:
        while True:
            for queue_id, action in self.scheduler.due(list(self.queues.queues.values())):
                try:
                    if action == "start":
                        self.queues.start(queue_id)
                    else:
                        await self.queues.stop(queue_id)
                except Exception as err:  # one problem must not end all schedules
                    log.error("A schedule could not run: %s", type(err).__name__)
            await asyncio.sleep(5)

    def _folders(self) -> list[Path]:
        """The folders that the user has chosen in the settings."""
        main = self.settings.download_dir
        return [Path(main), *(Path(folder_of(c, main)) for c in self.categories.all())]

    async def _clean_private_leftovers(self) -> None:
        """Unfinished files of private windows that a crash left behind."""
        found = await asyncio.to_thread(files.private_parts, self._folders())
        used = {item.temp_path for item in self.manager.items.values()}
        for path in found:
            if str(path) not in used:
                await asyncio.to_thread(files.delete_private, path)

    async def _renew_startup(self) -> None:
        try:
            await asyncio.to_thread(startup.set_start_with_windows, True)
        except OSError:
            log.warning("The startup setting could not be renewed")

    async def close(self) -> None:
        self.browser.close()
        for task in [self._clock, self._countdown, *self._tasks, *self._grabs.values()]:
            if task:
                task.cancel()
                await asyncio.wait({task})
        self.queues.running.clear()
        await self.manager.close()

    def _background(self, work) -> asyncio.Task:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return task

    async def snapshot(self) -> Snapshot:
        return copy.deepcopy(
            Snapshot(
                list(self.manager.items.values()),
                self.categories.all(),
                list(self.queues.queues.values()),
                self.settings,
                self.queues.running,
            )
        )

    # ---- adding ----

    def describe(
        self, url: str, name: str, size: int | None, resumable: bool, mime: str | None = None
    ) -> LinkInfo:
        category = find_category(self.categories.all(), name, mime)
        folder = folder_of(category, self.settings.download_dir)
        return LinkInfo(url, name, size, resumable, category.id if category else None, folder)

    async def check_link(self, url: str, context: RequestContext | None = None) -> LinkInfo:
        url, login = checked_url(url)
        env = self.manager.env_for(url, context or RequestContext(), login)
        if kind_of(url) is Kind.FTP:
            found = await ftp_task.probe_ftp(url, env.context, env)
            return self.describe(url, files.clean_name(name_from(url)), found.size, found.resumable)
        found = await http_task.probe_link(url, env.context, env)
        return self.describe(url, files.clean_name(found.name), found.size, found.resumable)

    def _find_url(self, url: str, but: int | None = None) -> Download | None:
        same = (i for i in self.manager.items.values() if i.url == url and i.id != but)
        return next((i for i in same if i.kind is not Kind.MEDIA), None)

    async def check_duplicate(self, url: str, save_dir: str, file_name: str) -> DuplicateInfo:
        old = self._find_url(checked_url(url)[0])
        path = Path(save_dir) / files.clean_name(file_name) if file_name else None
        exists = bool(path) and await asyncio.to_thread(path.exists)
        return DuplicateInfo(old.id if old else None, exists)

    async def add(
        self,
        download: Download,
        context: RequestContext | None = None,
        start_now: bool = True,
        on_duplicate: OnDuplicate = OnDuplicate.RENAME,
    ) -> int | None:
        item = copy.deepcopy(download)
        item.save_dir = item.save_dir or self.settings.download_dir
        if on_duplicate in (OnDuplicate.SKIP, OnDuplicate.RESUME):
            found = await self.check_duplicate(item.url, item.save_dir, item.file_name)
            old = self.manager.items.get(found.download_id)
            # A finished download has nothing to continue, so the link is downloaded again.
            if on_duplicate is OnDuplicate.RESUME and old and old.status is not Status.COMPLETED:
                await self.resume(old.id)
                return old.id
            if on_duplicate is OnDuplicate.SKIP and found:
                return None
        item.overwrite = on_duplicate is OnDuplicate.OVERWRITE
        self._check_queue(item.queue_id)
        item_id = await self.manager.add(item, context, start_now)
        if not start_now:
            self.queues.fill(item.queue_id)
        return item_id

    async def add_many(
        self, urls: list[str], queue_id: int, context: RequestContext | None = None
    ) -> int:
        self._check_queue(queue_id)
        checked = [checked_url(url)[0] and url for url in dict.fromkeys(urls)]
        context = context or RequestContext()
        order = self.manager.last_order(queue_id)
        for start in range(0, len(checked), 100):
            with self.manager.store.together():  # one write to the disk for all of them
                for number, url in enumerate(checked[start : start + 100], start + 1):
                    await self._add_waiting(url, queue_id, order + number, context)
            await asyncio.sleep(0)  # let the running downloads work
        self.queues.fill(queue_id)
        return len(checked)

    async def _add_waiting(
        self, url: str, queue_id: int, order: int, context: RequestContext
    ) -> None:
        """Never gives way to other tasks, because the database transaction is open."""
        clean = split_login(url)[0]
        info = self.describe(clean, files.clean_name(name_from(clean)), None, False)
        # The name stays open, because the server may suggest a better one.
        item = Download(url, "", info.save_dir, category_id=info.category_id)
        item.queue_id, item.queue_order = queue_id, order
        item.max_connections = self.settings.max_connections
        own = RequestContext(
            context.referrer, context.user_agent, list(context.cookies), private=context.private
        )
        await self.manager.add(item, own, start_now=False)

    async def confirm(self, download: Download, start_now: bool, on_duplicate: OnDuplicate) -> None:
        item = self._item(download.id)
        if item.id not in self.manager.held:
            raise _refuse("This download has already started")
        if on_duplicate in (OnDuplicate.SKIP, OnDuplicate.RESUME):
            old = self._find_url(item.url, but=item.id)
            path = Path(download.save_dir) / files.clean_name(download.file_name)
            going = old and old.status is not Status.COMPLETED
            if going and on_duplicate is OnDuplicate.RESUME:
                await self.manager.remove(item.id)
                await self.resume(old.id)
                return
            if on_duplicate is OnDuplicate.SKIP and (old or await asyncio.to_thread(path.exists)):
                await self.manager.remove(item.id)
                return
        item.overwrite = on_duplicate is OnDuplicate.OVERWRITE
        await self.edit(download)
        self.manager.held.discard(item.id)
        if start_now:
            await self.resume(item.id)
        else:
            self.queues.fill(item.queue_id)
            self._maybe_count_down()

    # ---- running ----

    def _item(self, item_id: int) -> Download:
        if item := self.manager.items.get(item_id):
            return item
        raise _refuse("This download is no longer in the list")

    async def pause(self, item_id: int) -> None:
        self._item(item_id)
        await self.manager.pause(item_id)

    async def resume(self, item_id: int) -> None:
        self._item(item_id)
        await self.manager.resume(item_id)

    async def restart(self, item_id: int) -> None:
        self._item(item_id)
        await self.manager.restart(item_id)

    async def remove(self, item_id: int, delete_file: bool = False) -> None:
        self._item(item_id)
        await self.manager.remove(item_id, delete_file)
        self.speeds.pop(item_id, None)
        self._maybe_count_down()

    async def refresh_link(self, item_id: int, url: str) -> None:
        self._item(item_id)
        await self.manager.refresh_link(item_id, url)

    async def pause_all(self) -> None:
        for queue_id in list(self.queues.running):
            await self.queues.stop(queue_id)
        for item in list(self.manager.items.values()):
            if self.manager.is_running(item.id):
                await self.manager.pause(item.id)

    async def resume_all(self) -> None:
        for item in list(self.manager.items.values()):
            if item.status is Status.PAUSED:
                self.manager.requeue(item.id)
        for queue_id in list(self.queues.queues):
            if self.queues.waiting(queue_id):
                self.queues.start(queue_id)

    async def set_speed_limit(self, rate: int | None, item_id: int | None = None) -> None:
        if rate is not None and rate < 1024:
            raise _refuse("The speed limit must be at least 1 KB per second")
        if item_id is None:
            self.settings.speed_limit = rate
            self.settings_store.save(self.settings)
            self.emit(ev.ListsChanged())
        else:
            self._item(item_id)
        self.manager.set_speed_limit(rate, item_id)
        if item_id is not None:
            self.emit(ev.DownloadChanged(copy.deepcopy(self._item(item_id))))

    async def edit(self, download: Download) -> None:
        self._item(download.id)
        async with self.manager.hands_off(download.id):  # copying a large file takes long
            await self._edit(download)
        self.queues.fill(download.queue_id or MAIN_QUEUE)

    async def _edit(self, download: Download) -> None:
        item = self._item(download.id)
        if self.manager.is_running(item.id):
            raise _refuse("Pause the download before changing it")
        self._check_queue(download.queue_id)
        # An empty name means "still open", so it never replaces a name that is known.
        name = files.clean_name(download.file_name) if download.file_name else item.file_name
        folder = str(Path(download.save_dir).absolute())
        if item.status is Status.COMPLETED and (name, folder) != (item.file_name, item.save_dir):
            raise _refuse("A finished file cannot be moved or renamed here")
        if download.checksum:
            try:
                download.checksum = ":".join(files.parse_checksum(download.checksum))
            except ValueError as err:
                raise DownloadError(ErrorCode.CHECKSUM, str(err)) from err
        if folder != item.save_dir and item.temp_path:
            # Never stopped halfway: the list must always name the complete copy.
            await run_to_end(self._move_part(item, Path(folder)))
        if download.queue_id not in (None, item.queue_id):
            item.queue_order = self.manager.last_order(download.queue_id) + 1
            item.queue_id = download.queue_id
        item.file_name, item.save_dir = name, folder
        item.category_id = download.category_id
        item.checksum = download.checksum
        item.max_connections = max(1, min(32, download.max_connections))
        self.manager.changed(item)

    async def _move_part(self, item: Download, folder: Path) -> None:
        """The unfinished file must be on the same drive as the finished one."""
        if item.kind is Kind.MEDIA:
            raise _refuse("The folder of a started video cannot be changed")
        old = Path(item.temp_path)
        if not old.exists():
            item.temp_path = None
            return
        if item.private:
            new = files.reserve_private(folder)
        else:
            _, new = files.reserve(folder, item.file_name, item.overwrite)
        try:
            await asyncio.to_thread(files.copy_safely, old, new)
        except OSError as err:
            new.unlink(missing_ok=True)
            raise files.disk_error(err) from err
        item.temp_path = str(new)
        item.save_dir = str(folder)
        self.manager.store.update(item)  # only now is the old part no longer needed
        try:
            old.unlink(missing_ok=True)
        except OSError:
            log.info("The old part file is in use and could not be deleted")

    def _job_ended(self, item: Download) -> None:
        self.speeds.pop(item.id, None)
        self.queues.job_ended(item)
        self._maybe_count_down()

    def _completed(self, item_id: int) -> None:
        if self.settings.scan_after_download and (item := self.manager.items.get(item_id)):
            self._background(self._scan(item))

    async def _scan(self, item: Download) -> None:
        clean, text = await scan.scan(Path(item.save_dir) / item.file_name)
        self.emit(ev.ScanFinished(item.id, clean, text))

    # ---- when finished ----

    def _queue_finished(self, queue: Queue) -> None:
        if queue.after_action:
            self._after = queue.after_action

    def _busy(self) -> bool:
        running = any(map(self.manager.is_running, self.manager.items))
        return bool(self.queues.running or self.manager.held or running)

    def _maybe_count_down(self) -> None:
        """Only when nothing else is running, so no other download is cut off."""
        if self._after and not self._busy() and not self._countdown:
            self._countdown = asyncio.create_task(self._count_down(self._after))

    async def _count_down(self, action: AfterAction) -> None:
        try:
            for left in range(COUNTDOWN, 0, -1):
                self.emit(ev.FinishCountdown(action, left))
                await asyncio.sleep(self.tick)
                if self._busy():
                    # A new download came in. The countdown starts again when that one has ended.
                    self.emit(ev.FinishCountdown(action, None))
                    return
            self._after = None
            self.emit(ev.FinishCountdown(action, 0))
        except asyncio.CancelledError:
            self._after = None
            self.emit(ev.FinishCountdown(action, None))
            raise
        finally:
            self._countdown = None
        if action is AfterAction.EXIT:
            self.emit(ev.ExitRequested())
            return
        try:
            await asyncio.to_thread(self.run_power, action)
        except Exception as err:
            log.error("Could not %s: %s", action, type(err).__name__)

    async def cancel_finish(self) -> None:
        if self._countdown:
            self._countdown.cancel()
        self._after = None

    # ---- organising ----

    async def save_category(self, category: Category) -> int:
        category = copy.deepcopy(category)
        category.name = category.name.strip()
        category.extensions = clean_extensions(category.extensions)
        category.folder = category.folder.strip() or files.clean_name(category.name)
        others = [c for c in self.categories.all() if c.id != category.id]
        if not category.name:
            raise _refuse("Give the category a name")
        if any(c.name.lower() == category.name.lower() for c in others):
            raise _refuse("There is already a category with this name")
        self.categories.save(category)
        self.emit(ev.ListsChanged())
        return category.id

    async def delete_category(self, category_id: int) -> None:
        for item in self.manager.items.values():
            if item.category_id == category_id:
                item.category_id = None
                self.manager.changed(item)
        self.categories.remove(category_id)
        self.emit(ev.ListsChanged())

    def _check_queue(self, queue_id: int | None) -> None:
        if queue_id is not None and queue_id not in self.queues.queues:
            raise _refuse("This queue no longer exists")

    async def save_queue(self, queue: Queue) -> int:
        queue = copy.deepcopy(queue)
        queue.name = queue.name.strip()
        if queue.id is not None:
            self._check_queue(queue.id)
        others = [q for q in self.queues.queues.values() if q.id != queue.id]
        if not queue.name:
            raise _refuse("Give the queue a name")
        if any(q.name.lower() == queue.name.lower() for q in others):
            raise _refuse("There is already a queue with this name")
        if not 1 <= queue.max_active <= 50:
            raise _refuse("A queue can run 1 to 50 downloads at once")
        if queue.schedule:
            try:
                check_schedule(queue.schedule)
            except ValueError as err:
                raise _refuse(str(err)) from err
        self.queue_store.save(queue)
        self.queues.queues[queue.id] = queue
        self.emit(ev.ListsChanged())
        self.queues.fill(queue.id)
        return queue.id

    async def delete_queue(self, queue_id: int) -> None:
        if queue_id == MAIN_QUEUE:
            raise _refuse("The main queue cannot be deleted")
        self._check_queue(queue_id)
        await self.queues.stop(queue_id)
        for item in list(self.manager.items.values()):
            if item.queue_id == queue_id:
                item.queue_order = self.manager.last_order(MAIN_QUEUE) + 1
                item.queue_id = MAIN_QUEUE
                self.manager.changed(item)
        self.queue_store.remove(queue_id)
        del self.queues.queues[queue_id]
        self.emit(ev.ListsChanged())

    async def start_queue(self, queue_id: int) -> None:
        self._check_queue(queue_id)
        self.queues.start(queue_id)

    async def stop_queue(self, queue_id: int) -> None:
        self._check_queue(queue_id)
        await self.queues.stop(queue_id)

    async def move(self, item_ids: list[int], queue_id: int, before_id: int | None) -> None:
        self._check_queue(queue_id)
        moving = [self._item(i) for i in dict.fromkeys(item_ids)]
        rest = [
            i for i in self.manager.items.values() if i.queue_id == queue_id and i not in moving
        ]
        rest.sort(key=lambda i: (i.queue_order or 0, i.id))
        place = next((n for n, i in enumerate(rest) if i.id == before_id), len(rest))
        for order, item in enumerate([*rest[:place], *moving, *rest[place:]], 1):
            if (item.queue_id, item.queue_order) != (queue_id, order):
                item.queue_id, item.queue_order = queue_id, order
                self.manager.changed(item)
        for running in list(self.queues.running):
            self.queues.fill(running)

    def _apply_settings(self) -> None:
        self.manager.limit.set_rate(self.settings.speed_limit)
        self.manager.config.proxy = self.settings.proxy or None

    async def save_settings(self, settings: Settings) -> None:
        settings = copy.deepcopy(settings)
        settings.download_dir = settings.download_dir or str(config.default_download_dir())
        if not Path(settings.download_dir).is_absolute():
            raise _refuse("Choose a full folder path")
        if not 1 <= settings.max_connections <= 32:
            raise _refuse("Use 1 to 32 connections")
        if settings.speed_limit is not None and settings.speed_limit < 1024:
            raise _refuse("The speed limit must be at least 1 KB per second")
        settings.proxy = (settings.proxy or "").strip() or None
        if settings.proxy:
            settings.proxy = await self._keep_proxy_login(settings.proxy)
        if settings.start_with_windows != self.settings.start_with_windows:
            try:
                await asyncio.to_thread(startup.set_start_with_windows, settings.start_with_windows)
            except OSError as err:
                raise _refuse("The system did not allow changing the startup setting") from err
        self.settings_store.save(settings)
        self.settings = settings
        self._apply_settings()
        self.emit(ev.ListsChanged())

    async def _keep_proxy_login(self, proxy: str) -> str:
        """Check the address. A password in it goes to Credential Manager, not the database."""
        text = "The proxy must look like http://host:port or socks5://host:port"
        try:
            address, login = split_login(proxy)
            scheme, _, rest = origin(address).partition("://")
        except ValueError:
            raise _refuse(text) from None
        if scheme not in ("http", "https", "socks5", "socks5h") or rest.startswith(":"):
            raise _refuse(text)
        if login:
            await self._change_login(logins.save_login, origin(address), login)
        return address

    async def save_login(self, address: str, login: Credentials | None) -> None:
        try:
            site = origin(address)
            valid = "://:" not in site and not site.endswith(":0")
        except ValueError:
            valid = False
        if not valid:
            raise _refuse("Use a full address, for example https://example.com")
        work = (logins.save_login, site, login) if login else (logins.delete_login, site)
        await self._change_login(*work)

    async def _change_login(self, *work) -> None:
        try:
            await asyncio.to_thread(*work)
        except logins.NoStore as err:
            raise _refuse("The password store of this PC is locked or missing") from err

    async def export_list(self, path: str) -> int:
        items = [copy.deepcopy(i) for i in self.manager.items.values() if not i.private]
        categories = {c.id: c.name for c in self.categories.all()}
        queues = {q.id: q.name for q in self.queues.queues.values()}
        try:
            return await asyncio.to_thread(
                transfer_list.write_list, Path(path), items, categories, queues
            )
        except OSError as err:
            raise files.disk_error(err) from err

    def _safe_folder(self, item: Download, category_id: int | None) -> str:
        """A list from another person must not choose where new files go, for example into the
        startup folder. It must not make Windows contact another computer either."""
        folder = os.path.normpath(item.save_dir)
        local = Path(folder).is_absolute() and not folder.startswith(("\\\\", "//"))
        ours = [Path(os.path.normpath(f)) for f in self._folders()]
        if item.status is Status.COMPLETED:
            return folder if local or Path(folder) in ours else self.settings.download_dir
        if any(Path(folder).is_relative_to(f) for f in ours):
            return folder
        category = next((c for c in self.categories.all() if c.id == category_id), None)
        return folder_of(category, self.settings.download_dir)

    async def import_list(self, path: str) -> int:
        try:
            rows = await asyncio.to_thread(transfer_list.read_list, Path(path))
        except ValueError as err:
            raise _refuse(str(err)) from err
        except OSError as err:
            raise DownloadError(ErrorCode.DISK_ERROR, "The file could not be read") from err
        known = {(i.url, i.kind) for i in self.manager.items.values()}
        categories = {c.name: c.id for c in self.categories.all()}
        queues = {q.name: q.id for q in self.queues.queues.values()}
        count = 0
        for item, category, queue in rows:
            if item.kind is not Kind.MEDIA and (item.url, item.kind) in known:
                continue
            known.add((item.url, item.kind))
            item.save_dir = self._safe_folder(item, categories.get(category))
            if item.file_name:
                item.file_name = files.clean_name(item.file_name)
            item.category_id = categories.get(category)
            item.queue_id = queues.get(queue, MAIN_QUEUE)
            await self.manager.add(item, start_now=False)
            count += 1
        return count

    # ---- video ----

    async def probe_media(
        self, url: str, context: RequestContext | None = None, longest: int = 5000
    ) -> MediaInfo:
        from tezload.media import probe

        url, _ = checked_url(url)
        env = self.manager.env_for(url, context or RequestContext())
        return await probe.probe_media(url, env.context, env.proxy_url, longest)

    async def add_media(
        self,
        info: MediaInfo,
        options: MediaOptions,
        save_dir: str | None = None,
        entries: list[int] | None = None,
        start_now: bool = True,
        file_name: str = "",
        context: RequestContext | None = None,
        hold: bool = False,
    ) -> list[int]:
        """`hold` keeps it out of its queue until the user has answered."""
        kind = "x.mp3" if options.audio_only else "x.mp4"
        guess = self.describe(info.url, kind, None, True)
        chosen = (
            [(info.entries[i].url, info.entries[i].title) for i in entries]
            if entries is not None
            else [(info.url, file_name or info.title)]
        )
        added = []
        for number, (url, title) in enumerate(chosen):
            item = Download(url, files.clean_name(title), save_dir or guess.save_dir, Kind.MEDIA)
            item.category_id = guess.category_id
            item.media_options = options.to_dict()
            # The first starts now. The rest of a playlist waits in the queue.
            direct = start_now and number == 0 and not hold
            added.append(await self.manager.add(item, copy.deepcopy(context), direct, hold))
        if start_now and not hold and len(added) > 1:
            self.queues.start(MAIN_QUEUE)
        return added

    def _proxy(self) -> str | None:
        """The user's proxy with its saved login."""
        return self.manager.env_for("https://github.com/", RequestContext()).proxy_url

    async def tool_status(self, check: bool = False) -> list[ToolStatus]:
        from tezload.media import tools

        return await tools.tool_status(check, proxy=self._proxy())

    async def update_tool(self, name: str) -> ToolStatus:
        from tezload.media import tools

        def progress(done: int, total: int | None) -> None:
            self.emit(ev.ToolProgress(name, done, total))

        return await tools.update_tool(name, progress, proxy=self._proxy())

    async def roll_back_tool(self, name: str) -> ToolStatus:
        from tezload.media import tools

        return await tools.roll_back_tool(name)

    # ---- grabber ----

    async def start_grab(self, options: GrabOptions) -> int:
        from tezload.grabber.crawler import Grabber

        options.url = checked_url(options.url)[0]
        if kind_of(options.url) is not Kind.HTTP:
            raise _refuse("The grabber works only with http and https pages")
        self._last_grab += 1
        job_id = self._last_grab
        config_ = dataclasses.replace(self.manager.config, proxy=self._proxy())
        work = Grabber(job_id, options, self.emit, config_).run()
        task = self._grabs[job_id] = asyncio.create_task(work)
        task.add_done_callback(lambda _: self._grabs.pop(job_id, None))
        return job_id

    async def stop_grab(self, job_id: int) -> None:
        if task := self._grabs.get(job_id):
            task.cancel()
            await asyncio.wait({task})

    # ---- browser ----

    async def browser_state(self) -> dict[str, str]:
        return dict(self.browser.browsers)

    async def register_browsers(self) -> list[str]:
        from tezload.ipc import registration

        def work() -> list[str]:
            return registration.register(registration.host_path(), config.data_dir())

        try:
            return await asyncio.to_thread(work)
        except OSError as err:
            raise _refuse("The system did not allow connecting the browsers") from err
