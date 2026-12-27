"""A list of links with checkboxes and filters, for batches, page links and the grabber."""

from dataclasses import dataclass

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QHeaderView,
    QLineEdit,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from tezload.ui import formatting
from tezload.ui.i18n import tr
from tezload.ui.patterns import extension_of, name_of
from tezload.ui.widgets import button, label, named, plain_tip, row

CHECK = Qt.ItemDataRole.CheckStateRole


@dataclass(slots=True)
class Link:
    url: str
    name: str
    text: str = ""
    size: int | None = None
    extension: str = ""
    checked: bool = True


class LinkModel(QAbstractTableModel):
    changed = Signal()  # checks or rows changed

    def __init__(self, headers: tuple[str, ...], parent=None):
        super().__init__(parent)
        self.headers = headers  # translation keys: name, then text or size
        self.links: list[Link] = []
        self.shown: list[Link] = []
        self._text = ""
        self._extension: str | None = None

    def set_links(self, links: list[Link]) -> None:
        self.beginResetModel()
        self.links = links
        self.shown = [link for link in links if self._fits(link)]
        self.endResetModel()
        self.changed.emit()

    def add_links(self, links: list[Link]) -> None:
        self.links += links
        fresh = [link for link in links if self._fits(link)]
        if fresh:
            first = len(self.shown)
            self.beginInsertRows(QModelIndex(), first, first + len(fresh) - 1)
            self.shown += fresh
            self.endInsertRows()
        self.changed.emit()

    def set_filter(self, text: str, extension: str | None) -> None:
        self._text, self._extension = text.casefold().strip(), extension
        self.beginResetModel()
        self.shown = [link for link in self.links if self._fits(link)]
        self.endResetModel()
        self.changed.emit()

    def _fits(self, link: Link) -> bool:
        if self._extension is not None and link.extension != self._extension:
            return False
        return not self._text or self._text in f"{link.name}\n{link.text}\n{link.url}".casefold()

    def check_shown(self, on: bool) -> None:
        for link in self.shown:
            link.checked = on
        self._repaint(0, len(self.shown) - 1)

    def toggle(self, places: list[int]) -> None:
        if places:
            on = not all(self.shown[place].checked for place in places)
            for place in places:
                self.shown[place].checked = on
            self._repaint(min(places), max(places))

    def _repaint(self, first: int, last: int) -> None:
        if last >= first:
            self.dataChanged.emit(self.index(first, 0), self.index(last, 0), [CHECK])
        self.changed.emit()

    def chosen(self) -> list[Link]:
        """Only what the user can see and has checked. Hidden links are never added by surprise."""
        return [link for link in self.shown if link.checked]

    def rowCount(self, parent=QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.shown)

    def columnCount(self, parent=QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.headers)

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if orientation == Qt.Orientation.Horizontal:
            if role == Qt.ItemDataRole.DisplayRole:
                return tr(self.headers[section])
            if role == Qt.ItemDataRole.TextAlignmentRole:
                return Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        return None

    def flags(self, index):
        base = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
        return base | Qt.ItemFlag.ItemIsUserCheckable if index.column() == 0 else base

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or index.row() >= len(self.shown):
            return None
        link = self.shown[index.row()]
        if index.column() == 0 and role == CHECK:
            return Qt.CheckState.Checked if link.checked else Qt.CheckState.Unchecked
        if role == Qt.ItemDataRole.DisplayRole:
            match self.headers[index.column()]:
                case "links.name":
                    return link.name
                case "links.size":
                    return formatting.size(link.size)
                case "links.length":
                    return link.text
                case "links.text":
                    return link.text
                case _:
                    return link.url
        if role == Qt.ItemDataRole.ToolTipRole:
            return plain_tip(link.url)
        return None

    def setData(self, index, value, role=Qt.ItemDataRole.EditRole) -> bool:
        if role != CHECK or not index.isValid():
            return False
        self.shown[index.row()].checked = Qt.CheckState(value) == Qt.CheckState.Checked
        self._repaint(index.row(), index.row())
        return True


class _Table(QTableView):
    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Space:
            self.model().toggle([i.row() for i in self.selectionModel().selectedRows()])
            return
        super().keyPressEvent(event)


class LinkList(QWidget):
    changed = Signal()

    def __init__(self, headers=("links.name", "links.address"), types: bool = True):
        super().__init__()
        self.model = LinkModel(headers, self)
        self.search = QLineEdit(placeholderText=tr("links.filter"), clearButtonEnabled=True)
        named(self.search, tr("links.filter"))
        self.types = QComboBox()
        named(self.types, tr("links.type"))
        self.types.setVisible(types)
        self.types.setMinimumWidth(130)
        self.all = button(tr("links.all"), lambda: self.model.check_shown(True))
        self.none = button(tr("links.none"), lambda: self.model.check_shown(False))
        self.count = label("", "muted", wrap=False)
        self.table = _Table()
        named(self.table, tr("links.list"))
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setShowGrid(False)
        self.table.setWordWrap(False)
        self.table.setTabKeyNavigation(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.table.verticalHeader().setDefaultSectionSize(30)
        head = self.table.horizontalHeader()
        head.setHighlightSections(False)
        head.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        for place, name in enumerate(headers):
            if name in ("links.size", "links.length"):
                head.setSectionResizeMode(place, QHeaderView.ResizeMode.Fixed)
                self.table.setColumnWidth(place, 110)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addLayout(row(self.search, self.types, self.all, self.none, stretch=0))
        layout.addWidget(self.table, 1)
        layout.addWidget(self.count)
        self.search.textChanged.connect(self._filter)
        self.types.activated.connect(self._filter)
        self._known: list[tuple[str, int]] | None = None
        self._timer = QTimer(self, singleShot=True, interval=100, timeout=self._update)
        self.model.changed.connect(self._later)
        self._update()

    def set_urls(self, urls: list[str], texts: list[str] | None = None) -> None:
        self.model.set_links(
            [make_link(url, texts[i] if texts else "") for i, url in enumerate(urls)]
        )
        self._update()

    def urls(self) -> list[str]:
        return [link.url for link in self.model.chosen()]

    def _filter(self) -> None:
        self.model.set_filter(self.search.text(), self.types.currentData())

    def _later(self) -> None:
        if not self._timer.isActive():
            self._timer.start()

    def _update(self) -> None:
        """Count again, and offer the file types that are in the list."""
        self._timer.stop()
        model = self.model
        counts: dict[str, int] = {}
        for link in model.links:
            counts[link.extension] = counts.get(link.extension, 0) + 1
        known = sorted(counts.items())
        if known != self._known:
            self._known = known
            current = self.types.currentData()
            self.types.clear()
            self.types.addItem(tr("links.every_type"), None)
            for ext, count in known:
                self.types.addItem(f"{ext or tr('links.other')} ({count})", ext)
            place = next((i for i, (ext, _) in enumerate(known) if ext == current), -1)
            self.types.setCurrentIndex(place + 1)
        chosen = len(model.chosen())
        self.count.setText(tr("links.count", chosen=chosen, shown=len(model.shown)))
        self.changed.emit()


def make_link(url: str, text: str = "", name: str = "", size: int | None = None) -> Link:
    name = name or name_of(url)
    return Link(url, name, text, size, extension_of(name))
