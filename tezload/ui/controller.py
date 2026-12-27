"""What the app knows (list, categories, queues, settings) and what it can do. No windows here."""

import logging
from dataclasses import replace
from pathlib import PureWindowsPath

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QGuiApplication

from tezload.core import events as ev
from tezload.core.api import Snapshot
from tezload.core.models import (
    ACTIVE,
    MAIN_QUEUE,
    Category,
    Download,
    ErrorCode,
    Queue,
    Settings,
    Status,
)
from tezload.ui import system
from tezload.ui.art import KIND_OF
from tezload.ui.bridge import Bridge
from tezload.ui.model import DownloadModel

log = logging.getLogger(__name__)


class Controller(QObject):
    loaded = Signal()  # the first snapshot is here
    lists_changed = Signal()  # categories or queues
    settings_changed = Signal(object, object)  # old, new
    queue_running = Signal()
    asked = Signal(object)  # an event that needs an answer or a message from a window
    status_changed = Signal(object, object)  # Row, old status
    network_changed = Signal(float)  # bytes per second, the whole PC
    started = Signal(int)  # the user has just started this download
    video_wanted = Signal(str)  # the user wants the video of this page

    def __init__(self, bridge: Bridge):
        super().__init__()
        self.bridge = bridge
        self.model = DownloadModel(self)
        self.categories: list[Category] = []
        self.queues: list[Queue] = [Queue("Main", id=MAIN_QUEUE)]
        self.running: set[int] = set()
        self.settings = Settings()
        self.browsers: dict[str, str] = {}
        self.ready = False
        self._early: list | None = None  # events that arrive while the snapshot is on its way
        self.copied = ""  # our own last copied text, so we never offer it back
        bridge.event.connect(self.on_event)

    # ---- loading ----

    def load(self) -> None:
        self._early = []
        self.bridge.call("snapshot", then=self._loaded, owner=self)

    def _loaded(self, snapshot: Snapshot) -> None:
        self.model.load(snapshot.downloads)
        self._use_lists(snapshot)
        # An event sent between copying and receiving the snapshot must not get lost.
        early, self._early = self._early or [], None
        for event in early:
            self.on_event(event)
        self.model.flush()
        self.ready = True
        self.loaded.emit()

    def refresh_lists(self) -> None:
        self.bridge.call("snapshot", then=self._use_lists, owner=self)

    def _use_lists(self, snapshot: Snapshot) -> None:
        self.categories, self.queues = snapshot.categories, snapshot.queues
        self.running = set(snapshot.running_queues)
        old, self.settings = self.settings, snapshot.settings
        self.lists_changed.emit()
        if old != self.settings:
            self.settings_changed.emit(old, self.settings)

    # ---- events ----

    def on_event(self, event) -> None:
        if self._early is not None:
            self._early.append(event)
            return
        if isinstance(event, ev.StatusChanged):
            row = self.model.get(event.download_id)
            old = row.item.status if row else None
            self.model.apply(event)
            if row:
                self.status_changed.emit(row, old)
            return
        if isinstance(event, ev.ScanFinished | ev.DownloadRemoved):
            self.model.apply(event)
            self.asked.emit(event)
            return
        if self.model.apply(event):
            return
        match event:
            case ev.NetworkSpeed():
                self.network_changed.emit(event.speed)
            case ev.QueueStateChanged():
                change = self.running.add if event.running else self.running.discard
                change(event.queue_id)
                self.queue_running.emit()
            case ev.ListsChanged():
                self.refresh_lists()
            case ev.BrowserConnected():
                self.browsers[event.browser] = event.version
                self.asked.emit(event)
            case _:
                self.asked.emit(event)

    # ---- facts ----

    def category(self, category_id: int | None) -> Category | None:
        return next((c for c in self.categories if c.id == category_id), None)

    def queue(self, queue_id: int | None) -> Queue | None:
        return next((q for q in self.queues if q.id == queue_id), None)

    def category_for(self, extension: str) -> Category | None:
        return next((c for c in self.categories if extension in c.extensions), None)

    def folder_for(self, category: Category | None) -> str:
        """Only joins texts. The engine creates the folder when it is needed."""
        base = PureWindowsPath(self.settings.download_dir)
        return str(base / category.folder) if category else str(base)

    def known_extensions(self) -> set[str]:
        return set(KIND_OF).union(*(c.extensions for c in self.categories))

    def active_count(self) -> int:
        return sum(row.active for row in self.model.rows.values())

    # ---- actions on downloads ----

    def pause(self, ids: list[int]) -> None:
        for item_id in ids:
            self.bridge.call("pause", item_id)

    def resume(self, ids: list[int]) -> None:
        for item_id in ids:
            self.bridge.call("resume", item_id)

    def restart(self, ids: list[int]) -> None:
        for item_id in ids:
            self.bridge.call("restart", item_id)

    def remove(self, ids: list[int], delete_file: bool = False) -> None:
        for item_id in ids:
            self.bridge.call("remove", item_id, delete_file)

    def move(self, ids: list[int], queue_id: int, before_id: int | None) -> None:
        if ids:
            self.bridge.call("move", ids, queue_id, before_id)

    def step(self, ids: list[int], direction: int) -> None:
        """Move the chosen rows one place up (-1) or down (1) inside the shown queue."""
        model = self.model
        if not ids or not model.can_reorder:
            return
        places = sorted(model.place_of(i) for i in ids if model.place_of(i) is not None)
        chosen = [model.view[place] for place in places]
        if direction < 0:
            target = places[0] - 1
        else:
            target = places[-1] + 2
        if target < 0 or places[-1] + direction >= len(model.view):
            return
        moving = set(chosen)
        before = next((i for i in model.view[target:] if i not in moving), None)
        self.move(chosen, model.filter.queue_id, before)

    def set_category(self, ids: list[int], category_id: int | None) -> None:
        for item_id in ids:
            if (row := self.model.get(item_id)) and not row.active:
                self.bridge.call("edit", replace(row.item, category_id=category_id))

    def open_file(self, item: Download, sure: bool = False, fail=None) -> None:
        self.bridge.run(system.open_path, full_path(item), sure, fail=fail)

    def open_folder(self, item: Download) -> None:
        self.bridge.run(system.show_in_folder, item.save_dir, item.file_name)

    def copy(self, text: str) -> None:
        self.copied = text
        QGuiApplication.clipboard().setText(text)

    # ---- settings ----

    def save_settings(self, new: Settings, then=None, fail=None, owner=None) -> None:
        def saved(_) -> None:
            old, self.settings = self.settings, new
            if old != new:
                self.settings_changed.emit(old, new)
            if then:
                then()

        self.bridge.call("save_settings", new, then=saved, fail=fail, owner=owner)


def full_path(item: Download) -> str:
    return str(PureWindowsPath(item.save_dir) / item.file_name)


def can_pause(status: Status) -> bool:
    return status in ACTIVE or status is Status.QUEUED


def can_resume(status: Status) -> bool:
    return status in (Status.PAUSED, Status.FAILED, Status.QUEUED)


def needs_link(item: Download) -> bool:
    return item.error_code == ErrorCode.LINK_EXPIRED
