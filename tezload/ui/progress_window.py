"""One download in its own window, from the start until the file can be opened."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QProgressBar,
    QTableWidget,
    QTableWidgetItem,
)

from tezload.core.models import Download, Status
from tezload.ui import formatting
from tezload.ui.controller import Controller, can_pause, can_resume
from tezload.ui.details import DetailsPanel
from tezload.ui.i18n import tr
from tezload.ui.model import Row, shown_name
from tezload.ui.widgets import Dialog, button, label, named, themed_icon

PART_COLUMNS = ("part", "done", "size", "percent")


class ProgressWindow(Dialog):
    """Closing it changes nothing: the download goes on, and the main window can show it again."""

    toggled = Signal(object)  # Download: pause it or let it go on
    removed = Signal(object)
    opened = Signal(object)
    parts_shown = True  # the last choice counts for the next window too

    def __init__(self, control: Controller, item_id: int, network: float | None = None):
        super().__init__(control.bridge, tr("status.downloading"))
        self.control, self.item_id = control, item_id
        self.setWindowFlag(Qt.WindowType.WindowMinimizeButtonHint)
        self.setMinimumWidth(720)
        self.percent = label("", "big", wrap=False)
        self.bar = QProgressBar(textVisible=False)
        self.details = DetailsPanel()
        self.details.setMinimumHeight(250)
        if network is not None:
            self.details.show_network(network)
        self.parts = QTableWidget(0, len(PART_COLUMNS))
        self.parts.verticalHeader().hide()
        self.parts.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.parts.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.parts.setShowGrid(False)
        self.parts.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.parts.horizontalHeader().setDefaultAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.parts.setFixedHeight(170)
        self.body.addWidget(self.percent)
        self.body.addWidget(self.bar)
        self.body.addWidget(self.details, 1)
        self.body.addWidget(self.parts)
        self.hint = label("", "muted")
        self.body.addWidget(self.hint)

        self.more = button("", self._toggle_parts, "flat")
        self.remove = button("", lambda: self._send(self.removed), icon="trash")
        self.folder = button("", self._open_folder, icon="folder")
        self.toggle = button("", lambda: self._send(self.toggled), "primary")
        self.open = button("", lambda: self._send(self.opened), "primary", "open")
        self.footer(self.more, None, self.remove, self.folder, self.toggle, self.open)
        self.retranslate()
        self.more.setFocus()  # not on a button that a careless Space would press

    @property
    def row(self) -> Row | None:
        return self.control.model.get(self.item_id)

    def _send(self, signal) -> None:
        if self.row:
            signal.emit(self.row.item)

    def _open_folder(self) -> None:
        if self.row:
            self.control.open_folder(self.row.item)

    def _toggle_parts(self) -> None:
        ProgressWindow.parts_shown = not ProgressWindow.parts_shown
        self.refresh()
        self.adjustSize()

    def retranslate(self) -> None:
        self.details.retranslate()
        self.parts.setHorizontalHeaderLabels([tr(f"progress.{name}") for name in PART_COLUMNS])
        named(self.parts, tr("progress.parts"))
        self.hint.setText(tr("progress.hint"))
        self.remove.setText(tr("progress.cancel"))
        self.folder.setText(tr("action.open_folder"))
        self.open.setText(tr("action.open"))
        self.refresh()

    def refresh(self) -> None:
        if (found := self.row) is None:
            return
        item = found.item
        done = found.percent
        shown = formatting.size(item.done_bytes) if done is None else f"{int(done)}%"
        self.percent.setText(shown)
        busy = done is None and found.active  # the size is not known: only movement can be shown
        self.bar.setRange(0, 0 if busy else 1000)
        if not busy:
            self.bar.setValue(int((done or 0) * 10))
        named(self.bar, tr("column.progress"))
        self.setWindowTitle(f"{shown} · {shown_name(item)}")
        self.details.show_row(found)
        self._show_parts(item)
        self._show_buttons(item)

    def _show_buttons(self, item: Download) -> None:
        finished = item.status is Status.COMPLETED
        pause = can_pause(item.status) and item.status is not Status.QUEUED
        self.toggle.setText(tr("action.pause" if pause else "action.resume"))
        self.toggle.setIcon(themed_icon("pause" if pause else "play", "on_accent"))
        self.toggle.setVisible(pause or can_resume(item.status))
        self.remove.setVisible(not finished)
        self.folder.setVisible(finished)
        self.open.setVisible(finished)
        self.hint.setVisible(not finished)

    def _show_parts(self, item: Download) -> None:
        """Videos and finished files have no parts to show."""
        parts = item.segments if item.status is not Status.COMPLETED else []
        self.more.setVisible(bool(parts))
        self.more.setText(tr("progress.hide" if self.parts_shown else "progress.show"))
        self.parts.setVisible(bool(parts) and self.parts_shown)
        if not self.parts_shown:
            return
        self.parts.setRowCount(len(parts))
        for place, part in enumerate(sorted(parts, key=lambda p: p.start)):
            size, done = part.end + 1 - part.start, part.pos - part.start
            percent = formatting.percent(done, size)
            texts = (
                str(place + 1),
                formatting.size(done),
                formatting.size(size),
                f"{int(percent or 0)}%",
            )
            for column, text in enumerate(texts):
                cell = self.parts.item(place, column)
                if cell is None:
                    self.parts.setItem(place, column, QTableWidgetItem(text))
                elif cell.text() != text:
                    cell.setText(text)


def side_by_side(window: ProgressWindow, number: int) -> None:
    """Several windows must not hide each other completely."""
    window.adjustSize()
    area = window.screen().availableGeometry()
    place = window.frameGeometry()
    place.moveCenter(area.center())
    step = 34 * (number % 6)
    x = min(place.left() + step, area.right() - place.width())
    y = min(place.top() + step, area.bottom() - place.height())
    window.move(max(area.left(), x), max(area.top(), y))
