"""The view of the download list, with the progress bar and drag and drop."""

from PySide6.QtCore import QItemSelection, QItemSelectionModel, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
)

from tezload.core.models import Status
from tezload.ui import theme
from tezload.ui.i18n import tr
from tezload.ui.model import ROW_ROLE, Column, DownloadModel, ids_from

WIDTHS = {
    Column.SIZE: 82,
    Column.PROGRESS: 150,
    Column.STATUS: 140,
    Column.SPEED: 86,
    Column.LEFT: 86,
    Column.ADDED: 128,
    Column.ORDER: 90,
}


def status_color(status: Status) -> str:
    c = theme.colors()
    return {
        Status.COMPLETED: c.good,
        Status.FAILED: c.bad,
        Status.PAUSED: c.warn,
        Status.QUEUED: c.muted,
    }.get(status, c.accent)


class ProgressDelegate(QStyledItemDelegate):
    def paint(self, painter: QPainter, option, index) -> None:
        self.parent().style().drawPrimitive(
            QStyle.PrimitiveElement.PE_PanelItemViewItem, option, painter, self.parent()
        )
        row = index.data(ROW_ROLE)
        if row is None:
            return
        c = theme.colors()
        area = option.rect.adjusted(8, 0, -8, 0)
        text_width = option.fontMetrics.horizontalAdvance("100%") + 8
        text = index.data()
        percent = row.percent
        if percent is None:  # the size is not known, so only the amount is shown
            painter.setPen(QColor(c.text))
            painter.drawText(area, Qt.AlignmentFlag.AlignVCenter, text)
            return
        bar = QRectF(area.left(), area.center().y() - 2.5, area.width() - text_width, 7)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(c.line))
        painter.drawRoundedRect(bar, 3.5, 3.5)
        if percent > 0:
            done = QRectF(bar)
            done.setWidth(max(7.0, bar.width() * percent / 100))
            painter.setBrush(QColor(status_color(row.item.status)))
            painter.drawRoundedRect(done, 3.5, 3.5)
        painter.restore()
        painter.setPen(QColor(c.text))
        place = QRect(area.right() - text_width, area.top(), text_width, area.height())
        painter.drawText(place, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, text)


class StatusDelegate(QStyledItemDelegate):
    def initStyleOption(self, option: QStyleOptionViewItem, index) -> None:
        super().initStyleOption(option, index)
        if row := index.data(ROW_ROLE):
            color = QColor(status_color(row.item.status))
            option.palette.setColor(QPalette.ColorRole.Text, color)
            option.palette.setColor(QPalette.ColorRole.HighlightedText, color)


class DownloadTable(QTableView):
    dropped = Signal(list, object)  # IDs, and the ID they are placed before (None: at the end)
    opened = Signal()  # Enter or double click

    def __init__(self, model: DownloadModel):
        super().__init__()
        self.setModel(model)
        self.setItemDelegateForColumn(Column.PROGRESS, ProgressDelegate(self))
        self.setItemDelegateForColumn(Column.STATUS, StatusDelegate(self))
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.setShowGrid(False)
        self.setWordWrap(False)
        self.setTabKeyNavigation(False)  # Tab leaves the list instead of walking through cells
        self.setIconSize(QSize(20, 20))
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self._line: int | None = None  # where a dragged row would land

        rows = self.verticalHeader()
        rows.hide()
        rows.setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        rows.setDefaultSectionSize(36)
        head = self.horizontalHeader()
        head.setHighlightSections(False)
        head.setSectionsMovable(True)
        head.setMinimumSectionSize(60)
        head.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        head.setSectionResizeMode(Column.NAME, QHeaderView.ResizeMode.Stretch)
        for column, width in WIDTHS.items():
            self.setColumnWidth(column, width)
        self.setColumnHidden(Column.ORDER, True)
        self.setSortingEnabled(True)
        self.sortByColumn(model.sort_column, Qt.SortOrder.DescendingOrder)

        # A big change resets the model, which would lose the selection and the place.
        self._kept: tuple[list[int], int | None, int] = ([], None, 0)
        model.modelAboutToBeReset.connect(self._remember)
        model.modelReset.connect(self._restore)
        self.doubleClicked.connect(lambda _: self.opened.emit())

    def selected_ids(self) -> list[int]:
        view = self.model().view
        return [view[i.row()] for i in self.selectionModel().selectedRows() if i.row() < len(view)]

    def select_id(self, item_id: int) -> None:
        place = self.model().place_of(item_id)
        if place is not None:
            self.selectRow(place)
            self.scrollTo(self.model().index(place, 0))

    def _remember(self) -> None:
        current = self.currentIndex()
        row = self.model().row_at(current.row()) if current.isValid() else None
        self._kept = (
            self.selected_ids(),
            row.item.id if row else None,
            self.verticalScrollBar().value(),
        )

    def _restore(self) -> None:
        ids, current, scroll = self._kept
        model = self.model()
        flags = QItemSelectionModel.SelectionFlag
        place = model.place_of(current) if current is not None else None
        if place is not None:
            self.selectionModel().setCurrentIndex(model.index(place, 0), flags.NoUpdate)
        places = sorted(p for i in ids if (p := model.place_of(i)) is not None)
        chosen = QItemSelection()
        start = 0
        last = len(Column) - 1
        for index in range(1, len(places) + 1):
            if index == len(places) or places[index] != places[index - 1] + 1:
                chosen.select(model.index(places[start], 0), model.index(places[index - 1], last))
                start = index
        self.selectionModel().select(chosen, flags.ClearAndSelect)
        self.verticalScrollBar().setValue(scroll)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not event.modifiers():
            self.opened.emit()
            return
        super().keyPressEvent(event)

    # ---- drag to reorder ----

    def _drop_place(self, y: int) -> int:
        """The row number before which the dragged rows would go."""
        row = self.rowAt(y)
        if row < 0:
            return self.model().rowCount()
        middle = self.rowViewportPosition(row) + self.rowHeight(row) / 2
        return row if y < middle else row + 1

    def _accepts(self, event) -> bool:
        return event.source() is self and self.model().can_reorder

    def dragEnterEvent(self, event) -> None:
        if self._accepts(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:
        super().dragMoveEvent(event)  # scrolls near the edges
        if self._accepts(event):
            self._line = self._drop_place(int(event.position().y()))
            self.viewport().update()
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._line = None
        self.viewport().update()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        place, self._line = self._drop_place(int(event.position().y())), None
        self.viewport().update()
        ids = ids_from(event.mimeData())
        if not ids or not self._accepts(event):
            event.ignore()
            return
        # The engine moves the rows. Copy tells Qt not to delete the dragged rows itself.
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.drop_ids(ids, place)

    def drop_ids(self, ids: list[int], place: int) -> None:
        moving = set(ids)
        before = next((i for i in self.model().view[place:] if i not in moving), None)
        self.dropped.emit(ids, before)

    # ---- extra painting ----

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        c = theme.colors()
        model = self.model()
        if model.rowCount() == 0:
            painter = QPainter(self.viewport())
            area = self.viewport().rect().adjusted(30, 30, -30, -30)
            painter.setPen(QColor(c.muted))
            text = tr("list.empty") if not model.rows else tr("list.nothing_found")
            flags = Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap
            painter.drawText(area, flags, text)
        elif self._line is not None:
            painter = QPainter(self.viewport())
            painter.setPen(QPen(QColor(c.accent), 2))
            if self._line < model.rowCount():
                y = self.rowViewportPosition(self._line)
            else:
                last = model.rowCount() - 1
                y = self.rowViewportPosition(last) + self.rowHeight(last)
            painter.drawLine(0, y, self.viewport().width(), y)
