"""The list on the left: status, categories and queues, each with a number."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QAbstractItemView, QHeaderView, QTreeWidget, QTreeWidgetItem

from tezload.core.models import MAIN_QUEUE, Category, Queue
from tezload.ui.art import KIND_OF
from tezload.ui.i18n import tr
from tezload.ui.model import GROUPS, ids_from
from tezload.ui.widgets import themed_icon

KEY = Qt.ItemDataRole.UserRole
GROUP_ICONS = {
    "all": "all",
    "active": "download",
    "waiting": "clock",
    "paused": "pause",
    "finished": "check",
    "failed": "warning",
}


def queue_name(queue: Queue) -> str:
    """The main queue has a fixed English name in the database, so it is translated here."""
    return tr("queue.main") if queue.id == MAIN_QUEUE and queue.name == "Main" else queue.name


def category_icon(category: Category) -> str:
    kinds = [KIND_OF[ext] for ext in category.extensions if ext in KIND_OF]
    return max(set(kinds), key=kinds.count) if kinds else "tag"


class Sidebar(QTreeWidget):
    chosen = Signal(str, object)  # "group", "category" or "queue", and its name or ID
    queue_menu = Signal(int, object)  # queue ID, place on the screen
    category_menu = Signal(int, object)
    dropped = Signal(list, int)  # download IDs, queue ID

    def __init__(self):
        super().__init__()
        self.setObjectName("sidebar")
        self.setColumnCount(2)
        self.setHeaderHidden(True)
        self.setRootIsDecorated(False)
        self.setIndentation(8)
        self.setIconSize(QSize(18, 18))
        self.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DropOnly)
        self.setExpandsOnDoubleClick(False)
        head = self.header()
        head.setStretchLastSection(False)
        head.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        head.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        self.items: dict[tuple[str, object], QTreeWidgetItem] = {}
        self._quiet = False
        self.currentItemChanged.connect(self._changed)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._menu)

    def fill(self, categories: list[Category], queues: list[Queue], running: set[int]) -> None:
        """Build everything again. The selected line stays selected when it still exists."""
        current = self.current_key()
        self._quiet = True
        self.clear()
        self.items = {}
        self._section(
            "sidebar.library",
            [(("group", g), tr(f"group.{g}"), GROUP_ICONS[g]) for g in GROUPS],
        )
        self._section(
            "sidebar.categories",
            [(("category", c.id), c.name, category_icon(c)) for c in categories],
        )
        self._section(
            "sidebar.queues",
            [(("queue", q.id), queue_name(q), "queue") for q in queues],
        )
        self.expandAll()
        self._quiet = False
        self.show_running(running)
        if current not in self.items:
            current = ("group", "all")
        self.select(current)

    def _section(self, title: str, lines: list) -> None:
        head = QTreeWidgetItem([tr(title), ""])
        head.setFlags(Qt.ItemFlag.ItemIsEnabled)
        font = self.font()
        font.setPointSizeF(font.pointSizeF() * 0.85)
        font.setBold(True)
        head.setFont(0, font)
        self.addTopLevelItem(head)
        for key, text, icon in lines:
            item = QTreeWidgetItem([text, ""])
            item.setIcon(0, themed_icon(icon, "muted"))
            item.setToolTip(0, text)
            item.setData(0, KEY, key)
            item.setTextAlignment(1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            head.addChild(item)
            self.items[key] = item

    def show_running(self, running: set[int]) -> None:
        for (kind, value), item in self.items.items():
            if kind == "queue":
                on = value in running
                item.setIcon(0, themed_icon("play" if on else "queue", "good" if on else "muted"))
                state = tr("queue.is_running") if on else tr("queue.is_stopped")
                item.setToolTip(0, f"{item.text(0)}: {state}")
                item.setData(0, Qt.ItemDataRole.AccessibleDescriptionRole, state)

    def show_counts(self, counts: dict) -> None:
        for key, item in self.items.items():
            count = str(counts.get(key, 0) or "")
            if item.text(1) != count:
                item.setText(1, count)

    def current_key(self) -> tuple[str, object] | None:
        item = self.currentItem()
        key = item.data(0, KEY) if item else None
        return tuple(key) if key else None

    def select(self, key: tuple[str, object], quiet: bool = False) -> None:
        if item := self.items.get(key):
            self._quiet = quiet
            self.setCurrentItem(item)
            self._quiet = False

    def _changed(self, item, _old) -> None:
        if not self._quiet and item and (key := item.data(0, KEY)):
            self.chosen.emit(*key)

    def _menu(self, place) -> None:
        item = self.itemAt(place)
        key = item.data(0, KEY) if item else None
        if key and key[0] in ("queue", "category"):
            signal = self.queue_menu if key[0] == "queue" else self.category_menu
            signal.emit(key[1], self.viewport().mapToGlobal(place))

    # ---- drop downloads on a queue ----

    def _queue_at(self, event) -> int | None:
        item = self.itemAt(event.position().toPoint())
        key = item.data(0, KEY) if item else None
        return key[1] if key and key[0] == "queue" and ids_from(event.mimeData()) else None

    def dragEnterEvent(self, event) -> None:
        if ids_from(event.mimeData()):
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        if self._queue_at(event) is None:
            event.ignore()
        else:
            event.acceptProposedAction()

    def dropEvent(self, event) -> None:
        queue_id = self._queue_at(event)
        if queue_id is None:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.dropped.emit(ids_from(event.mimeData()), queue_id)
