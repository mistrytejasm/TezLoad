"""The download list. It sorts and filters by itself, which is much faster in Python than a
QSortFilterProxyModel that asks one question for each row."""

import datetime as dt
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import IntEnum

from PySide6.QtCore import (
    QAbstractTableModel,
    QByteArray,
    QMimeData,
    QModelIndex,
    Qt,
    QTimer,
    Signal,
)

from tezload.core import events as ev
from tezload.core.models import ACTIVE, Download, ErrorCode, Status
from tezload.ui import formatting
from tezload.ui.art import kind_icon
from tezload.ui.i18n import tr, tr_error
from tezload.ui.patterns import extension_of, name_of
from tezload.ui.widgets import plain_tip, themed_icon

MIME = "application/x-tezload-ids"
ROW_ROLE = Qt.ItemDataRole.UserRole
HISTORY = 240  # about one minute, at 4 progress events per second


def shown_name(item: Download) -> str:
    """The name is empty until the server has told us, for links that were added together."""
    return item.file_name or name_of(item.url)


def is_private(item: Download) -> bool:
    """From a private browser window: kept in memory only, and marked by a negative ID."""
    return item.id is not None and item.id < 0


class Column(IntEnum):
    NAME = 0
    SIZE = 1
    PROGRESS = 2
    STATUS = 3
    SPEED = 4
    LEFT = 5
    ADDED = 6
    ORDER = 7


HEADERS = {
    Column.NAME: "column.name",
    Column.SIZE: "column.size",
    Column.PROGRESS: "column.progress",
    Column.STATUS: "column.status",
    Column.SPEED: "column.speed",
    Column.LEFT: "column.left",
    Column.ADDED: "column.added",
    Column.ORDER: "column.order",
}
MOVING = {Column.PROGRESS, Column.SPEED, Column.LEFT}  # these change while downloading


@dataclass(slots=True)
class Row:
    item: Download
    speed: float = 0.0
    eta: float | None = None
    connections: int = 0
    history: deque = field(default_factory=lambda: deque(maxlen=HISTORY))
    scan: tuple[bool | None, str] | None = None
    no_resume: bool = False

    @property
    def active(self) -> bool:
        return self.item.status in ACTIVE

    @property
    def percent(self) -> float | None:
        return formatting.percent(self.item.done_bytes, self.item.total_bytes, self.item.status)


GROUPS: dict[str, frozenset[Status] | None] = {
    "all": None,
    "active": ACTIVE,
    "waiting": frozenset({Status.QUEUED}),
    "paused": frozenset({Status.PAUSED}),
    "finished": frozenset({Status.COMPLETED}),
    "failed": frozenset({Status.FAILED}),
}


@dataclass(slots=True)
class Filter:
    group: str = "all"
    category_id: int | None = None
    queue_id: int | None = None
    added: str = "any"  # any, today, week, month, older
    text: str = ""

    def test(self) -> Callable[[Row], bool]:
        statuses = GROUPS[self.group]
        words = self.text.casefold().split()
        category, queue = self.category_id, self.queue_id
        start, end = _period(self.added)

        def fits(row: Row) -> bool:
            item = row.item
            return (
                (statuses is None or item.status in statuses)
                and (category is None or item.category_id == category)
                and (queue is None or item.queue_id == queue)
                and (not start or item.created_at >= start)
                and (not end or item.created_at < end)
                and (not words or all(w in shown_name(item).casefold() for w in words))
            )

        return fits


def _period(name: str) -> tuple[str, str]:
    """Limits in the same UTC text form as Download.created_at."""
    today = dt.datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)

    def before(days: int) -> str:
        return (today - dt.timedelta(days=days)).astimezone(dt.UTC).isoformat(timespec="seconds")

    return {
        "today": (before(0), ""),
        "week": (before(6), ""),
        "month": (before(29), ""),
        "older": ("", before(29)),
    }.get(name, ("", ""))


_STATUS_ORDER = {status: number for number, status in enumerate(Status)}
_KEYS: dict[Column, Callable[[Row], object]] = {
    Column.NAME: lambda r: shown_name(r.item).casefold(),
    Column.SIZE: lambda r: -1 if r.item.total_bytes is None else r.item.total_bytes,
    Column.PROGRESS: lambda r: -1.0 if r.percent is None else r.percent,
    Column.STATUS: lambda r: _STATUS_ORDER[r.item.status],
    Column.SPEED: lambda r: r.speed,
    Column.LEFT: lambda r: float("inf") if r.eta is None else r.eta,
    Column.ADDED: lambda r: r.item.created_at,
    Column.ORDER: lambda r: (r.item.queue_id or 0, r.item.queue_order or 0),
}


def status_text(row: Row) -> str:
    item = row.item
    if item.status is Status.FAILED:
        if item.error_code == ErrorCode.PROTECTED:
            return tr("error.protected")
        return tr_error(item.error_text)
    return tr(f"status.{item.status}")


class DownloadModel(QAbstractTableModel):
    """Changes are collected and shown together, a few times per second."""

    refreshed = Signal(object)  # set of changed download IDs, after the rows were updated
    counted = Signal()  # a status, category or queue changed, so the numbers must be counted again

    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows: dict[int, Row] = {}
        self.view: list[int] = []  # IDs in the shown order
        self._place: dict[int, int] = {}
        self.filter = Filter()
        self.sort_column = Column.ADDED
        self.descending = True
        self._changed: set[int] = set()
        self._regroup = False
        self._timer = QTimer(self, singleShot=True, timeout=self.flush)

    # ---- what the engine says ----

    def load(self, downloads: list[Download]) -> None:
        self.rows = {item.id: Row(item) for item in downloads}
        self._regroup = True
        self._changed = set(self.rows)
        self.flush()

    def apply(self, event) -> bool:
        """Use one engine event. True when it was about the list."""
        match event:
            case ev.DownloadAdded() | ev.DownloadChanged():
                item = event.download
                if item.id in self.rows:
                    self.rows[item.id].item = item
                else:
                    self.rows[item.id] = Row(item)
                self._touch(item.id, True)
            case ev.DownloadRemoved():
                if self.rows.pop(event.download_id, None):
                    self._touch(event.download_id, True)
            case ev.StatusChanged():
                self._status(event)
            case ev.ProgressChanged():
                self._progress(event)
            case ev.ResumeUnavailable():
                if row := self.rows.get(event.download_id):
                    row.no_resume = True
                    self._touch(event.download_id, False)
            case ev.ScanFinished():
                if row := self.rows.get(event.download_id):
                    row.scan = (event.clean, event.text)
                    self._touch(event.download_id, False)
            case _:
                return False
        return True

    def _status(self, event: ev.StatusChanged) -> None:
        row = self.rows.get(event.download_id)
        if row is None:
            return
        item = row.item
        item.status = event.status
        item.error_code, item.error_text = event.error_code, event.error_text
        if event.status not in ACTIVE:
            row.speed, row.eta, row.connections = 0.0, None, 0
        if event.status is Status.COMPLETED:
            item.completed_at = dt.datetime.now(dt.UTC).isoformat(timespec="seconds")
            if item.total_bytes is not None:
                item.done_bytes = item.total_bytes
        self._touch(event.download_id, True)

    def _progress(self, event: ev.ProgressChanged) -> None:
        row = self.rows.get(event.download_id)
        if row is None:
            return
        item = row.item
        item.done_bytes, item.total_bytes = event.done_bytes, event.total_bytes
        item.segments = list(event.segments)
        if item.status in ACTIVE:
            row.speed, row.eta, row.connections = event.speed, event.eta_seconds, event.connections
            row.history.append(event.speed)
        self._touch(event.download_id, False)

    def _touch(self, item_id: int, regroup: bool) -> None:
        self._changed.add(item_id)
        self._regroup |= regroup
        wait = 40 if regroup else 250
        if not self._timer.isActive() or self._timer.remainingTime() > wait:
            self._timer.start(wait)

    def flush(self) -> None:
        """Show everything that was collected."""
        self._timer.stop()
        changed, self._changed = self._changed, set()
        regroup, self._regroup = self._regroup, False
        if regroup or (changed and self.sort_column in MOVING):
            self._arrange()
        self._repaint(changed)
        if changed:
            self.refreshed.emit(changed)
        if regroup:
            self.counted.emit()

    def _repaint(self, ids: set[int]) -> None:
        places = sorted(p for i in ids if (p := self._place.get(i)) is not None)
        last = len(Column) - 1
        start = 0
        for index in range(1, len(places) + 1):
            # Rows that follow each other are sent as one block.
            if index == len(places) or places[index] != places[index - 1] + 1:
                first, end = places[start], places[index - 1]
                self.dataChanged.emit(self.index(first, 0), self.index(end, last))
                start = index

    # ---- sorting and filtering ----

    def set_filter(self, new: Filter) -> None:
        self.filter = new
        self._arrange()

    def sort(self, column: int, order=Qt.SortOrder.AscendingOrder) -> None:
        self.sort_column = Column(column)
        self.descending = order == Qt.SortOrder.DescendingOrder
        self._arrange()

    def _wanted(self) -> list[int]:
        fits = self.filter.test()
        key = _KEYS[self.sort_column]
        # Sorting by ID first keeps equal rows in a steady order.
        shown = sorted((i for i, row in self.rows.items() if fits(row)), reverse=self.descending)
        shown.sort(key=lambda i: key(self.rows[i]), reverse=self.descending)
        return shown

    def _arrange(self) -> None:
        new = self._wanted()
        old = self.view
        if new == old:
            return
        old_set, new_set = set(old), set(new)
        gone = [place for place, i in enumerate(old) if i not in new_set]
        fresh = [place for place, i in enumerate(new) if i not in old_set]
        if len(gone) + len(fresh) > 30:
            self.beginResetModel()
            self._set_view(new)
            self.endResetModel()
            return
        nowhere = QModelIndex()
        for place in reversed(gone):
            self.beginRemoveRows(nowhere, place, place)
            self._set_view(self.view[:place] + self.view[place + 1 :])
            self.endRemoveRows()
        kept = [i for i in new if i in old_set]
        if kept != self.view:
            self.layoutAboutToBeChanged.emit()
            before = self.persistentIndexList()
            ids = [self.view[index.row()] for index in before]
            self._set_view(kept)
            after = [
                self.index(self._place[i], index.column())
                for i, index in zip(ids, before, strict=True)
            ]
            self.changePersistentIndexList(before, after)
            self.layoutChanged.emit()
        for place in fresh:
            self.beginInsertRows(nowhere, place, place)
            self._set_view(self.view[:place] + [new[place]] + self.view[place:])
            self.endInsertRows()

    def _set_view(self, view: list[int]) -> None:
        self.view = view
        self._place = {item_id: place for place, item_id in enumerate(view)}

    # ---- questions about the list ----

    def row_at(self, place: int) -> Row | None:
        return self.rows.get(self.view[place]) if 0 <= place < len(self.view) else None

    def place_of(self, item_id: int) -> int | None:
        return self._place.get(item_id)

    def get(self, item_id: int) -> Row | None:
        return self.rows.get(item_id)

    def total_speed(self) -> float:
        return sum(row.speed for row in self.rows.values() if row.active)

    def counts(self) -> dict[tuple[str, object], int]:
        """Numbers for the sidebar: ("group", name), ("category", id) and ("queue", id)."""
        by_status: dict[Status, int] = {}
        result: dict[tuple[str, object], int] = {}
        for row in self.rows.values():
            item = row.item
            by_status[item.status] = by_status.get(item.status, 0) + 1
            for key in (("category", item.category_id), ("queue", item.queue_id)):
                result[key] = result.get(key, 0) + 1
        for name, statuses in GROUPS.items():
            result["group", name] = (
                len(self.rows)
                if statuses is None
                else sum(by_status.get(status, 0) for status in statuses)
            )
        return result

    @property
    def can_reorder(self) -> bool:
        return (
            self.filter.queue_id is not None
            and self.sort_column is Column.ORDER
            and not self.descending
        )

    # ---- Qt model ----

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.view)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(Column)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal and 0 <= section < len(Column):
            if role == Qt.ItemDataRole.DisplayRole:
                return tr(HEADERS[Column(section)])
            if role == Qt.ItemDataRole.TextAlignmentRole:
                return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        return None

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        row = self.row_at(index.row()) if index.isValid() else None
        if row is None:
            return None
        if role == ROW_ROLE:
            return row
        column = index.column()
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return self._text(row, column)
        if role == Qt.ItemDataRole.DecorationRole and column == Column.NAME:
            return themed_icon(kind_icon(extension_of(shown_name(row.item))), "muted")
        if role == Qt.ItemDataRole.ToolTipRole:
            if column == Column.NAME:
                return plain_tip(shown_name(row.item))
            if column == Column.STATUS:
                return plain_tip(status_text(row))
        return None

    def _text(self, row: Row, column: int) -> str:
        item = row.item
        match column:
            case Column.NAME:
                return shown_name(item)
            case Column.SIZE:
                return formatting.size(item.total_bytes)
            case Column.PROGRESS:
                done = row.percent
                return formatting.size(item.done_bytes) if done is None else f"{int(done)}%"
            case Column.STATUS:
                return status_text(row)
            case Column.SPEED:
                return formatting.speed(row.speed) if row.active else ""
            case Column.LEFT:
                return formatting.duration(row.eta) if row.active else ""
            case Column.ADDED:
                return formatting.when(item.created_at)
            case Column.ORDER:
                return "" if item.queue_order is None else str(index_in_queue(self, row))
        return ""

    def flags(self, index):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        if index.isValid():
            return base | Qt.ItemFlag.ItemIsDragEnabled | Qt.ItemFlag.ItemNeverHasChildren
        return Qt.ItemFlag.ItemIsDropEnabled  # only between rows, never onto one

    def mimeTypes(self) -> list[str]:
        return [MIME]

    def mimeData(self, indexes) -> QMimeData:
        ids = [self.view[place] for place in sorted({index.row() for index in indexes})]
        data = QMimeData()
        data.setData(MIME, QByteArray(",".join(map(str, ids)).encode()))
        return data

    def supportedDropActions(self):
        return Qt.DropAction.MoveAction


def index_in_queue(model: DownloadModel, row: Row) -> int:
    """1, 2, 3... for people, instead of the saved order numbers."""
    if model.can_reorder and (place := model.place_of(row.item.id)) is not None:
        return place + 1
    return row.item.queue_order or 0


def ids_from(data: QMimeData) -> list[int]:
    if not data.hasFormat(MIME):
        return []
    try:
        return [int(part) for part in bytes(data.data(MIME)).decode().split(",")]
    except ValueError:
        return []
