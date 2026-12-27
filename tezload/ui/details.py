"""The panel under the list: facts, live connections and the speed of one download."""

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QFrame, QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from tezload.core.models import ErrorCode, Status
from tezload.ui import formatting, theme
from tezload.ui.i18n import tr, tr_error
from tezload.ui.model import HISTORY, Row, shown_name, status_text
from tezload.ui.widgets import Notice, label, plain_tip, set_role


class SegmentView(QWidget):
    """The whole file as one bar. Every connection fills its own part."""

    def __init__(self):
        super().__init__()
        self.setMinimumHeight(30)
        self.setMaximumHeight(30)
        self._parts: list[tuple[float, float, float]] = []  # start, position, end: 0 to 1
        self._color = "accent"

    def show_row(self, row: Row | None) -> None:
        self._parts = []
        self._color = "good" if row and row.item.status is Status.COMPLETED else "accent"
        if row and row.item.total_bytes:
            total = row.item.total_bytes
            if row.item.segments and row.item.status is not Status.COMPLETED:
                self._parts = [
                    (s.start / total, s.pos / total, (s.end + 1) / total) for s in row.item.segments
                ]
            else:
                self._parts = [(0.0, (row.percent or 0) / 100, 1.0)]
        self.setAccessibleName(tr("details.parts", count=len(self._parts)))
        self.update()

    def paintEvent(self, event) -> None:
        c = theme.colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        area = QRectF(self.rect()).adjusted(0, 3, 0, -3)
        painter.setBrush(QColor(c.raised))
        painter.drawRoundedRect(area, 5, 5)
        wide = area.width()
        for start, position, end in self._parts:
            if position > start:
                done = QRectF(area.left() + start * wide, area.top(), 0, area.height())
                done.setWidth(max(1.5, (position - start) * wide))
                painter.setBrush(QColor(getattr(c, self._color)))
                painter.drawRoundedRect(done, 3, 3)
            if end < 0.9999:  # a thin line between two connections
                painter.setBrush(QColor(c.surface))
                painter.drawRect(QRectF(area.left() + end * wide - 1, area.top(), 2, area.height()))


class SpeedGraph(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(74)
        self._points: list[float] = []

    def show_row(self, row: Row | None) -> None:
        self._points = list(row.history) if row else []
        now = formatting.speed(self._points[-1]) if self._points else formatting.UNKNOWN
        self.setAccessibleName(tr("details.graph", speed=now))
        self.update()

    def paintEvent(self, event) -> None:
        c = theme.colors()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        area = QRectF(self.rect()).adjusted(0, 2, -1, -2)
        painter.setPen(QPen(QColor(c.line), 1))
        for part in (0.0, 0.5, 1.0):
            y = area.top() + area.height() * part
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
        top = max(self._points, default=0) * 1.15
        if top <= 0 or len(self._points) < 2:
            painter.setPen(QColor(c.muted))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, tr("details.no_speed"))
            return
        step = area.width() / (HISTORY - 1)
        first = area.right() - step * (len(self._points) - 1)
        curve = [
            QPointF(first + step * i, area.bottom() - value / top * area.height())
            for i, value in enumerate(self._points)
        ]
        accent = QColor(c.accent)
        fill = QColor(accent)
        fill.setAlpha(50)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawPolygon(
            QPolygonF([QPointF(first, area.bottom()), *curve, QPointF(area.right(), area.bottom())])
        )
        painter.setPen(QPen(accent, 2))
        painter.drawPolyline(QPolygonF(curve))
        painter.setPen(QColor(c.muted))
        painter.drawText(
            area.adjusted(6, 3, 0, 0), Qt.AlignmentFlag.AlignTop, formatting.speed(top / 1.15)
        )


FACTS = ("status", "size", "speed", "network", "left", "connections", "resume", "folder")


class DetailsPanel(QFrame):
    new_link = Signal(int)
    restart = Signal(int)
    resume = Signal(int)

    def __init__(self):
        super().__init__()
        self.setObjectName("card")
        self.item_id: int | None = None
        self._row: Row | None = None
        self._network: float | None = None
        self.title = label("", "heading", wrap=False)
        self.title.setMinimumWidth(60)
        self.empty = label("", "muted")
        self.empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.notice = Notice(closable=False)
        self.segments = SegmentView()
        self.graph = SpeedGraph()
        self.captions: dict[str, QLabel] = {}
        self.values: dict[str, QLabel] = {}

        facts = QGridLayout()
        facts.setHorizontalSpacing(12)
        facts.setVerticalSpacing(5)
        for place, name in enumerate(FACTS):
            caption, value = label("", "muted", wrap=False), label("", wrap=False)
            value.setMinimumWidth(40)
            self.captions[name], self.values[name] = caption, value
            facts.addWidget(caption, place, 0)
            facts.addWidget(value, place, 1)
        facts.setColumnStretch(1, 1)
        facts.setRowStretch(len(FACTS), 1)

        self.parts_text = label("", "muted", wrap=False)
        self.graph_text = label("", "muted", wrap=False)
        right = QVBoxLayout()
        right.setSpacing(4)
        right.addWidget(self.parts_text)
        right.addWidget(self.segments)
        right.addWidget(self.graph_text)
        right.addWidget(self.graph, 1)

        columns = QHBoxLayout()
        columns.setSpacing(24)
        columns.addLayout(facts, 4)
        columns.addLayout(right, 6)
        self.content = QWidget()
        inside = QVBoxLayout(self.content)
        inside.setContentsMargins(0, 0, 0, 0)
        inside.setSpacing(8)
        inside.addWidget(self.title)
        inside.addWidget(self.notice)
        inside.addLayout(columns, 1)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.addWidget(self.empty, 1)
        outer.addWidget(self.content, 1)
        self.retranslate()

    def retranslate(self) -> None:
        self.setAccessibleName(tr("details.title"))
        self.empty.setText(tr("details.empty"))
        self.graph_text.setText(tr("details.speed_graph"))
        for name, caption in self.captions.items():
            caption.setText(tr(f"details.{name}"))
        self.show_row(self._row)

    def show_network(self, speed: float) -> None:
        self._network = speed
        if self._row:
            self._set("network", formatting.network(speed))

    def show_row(self, row: Row | None) -> None:
        self._row = row
        self.item_id = row.item.id if row else None
        self.content.setVisible(row is not None)
        self.empty.setVisible(row is None)
        if row is None:
            return
        item = row.item
        self._elide(self.title, shown_name(item))
        total, done = formatting.size(item.total_bytes), formatting.size(item.done_bytes)
        finished = item.status is Status.COMPLETED
        # An error has its own line above, with room for the full text.
        failed = item.status is Status.FAILED
        self._set("status", tr("group.failed") if failed else status_text(row))
        self._set("size", total if finished else tr("details.size_of", done=done, total=total))
        self._set("speed", formatting.speed(row.speed))
        known = self._network is not None
        self._set("network", formatting.network(self._network) if known else formatting.UNKNOWN)
        self._set("left", formatting.duration(row.eta))
        self._set("connections", str(row.connections) if row.active else formatting.UNKNOWN)
        self._set("resume", self._resume_text(row))
        self._set("folder", item.save_dir)
        self.parts_text.setText(tr("details.parts", count=max(1, len(item.segments))))
        self.segments.show_row(row)
        self.graph.show_row(row)
        self._show_notice(row)

    def _resume_text(self, row: Row) -> str:
        if row.item.status is Status.COMPLETED:
            return formatting.UNKNOWN
        if row.item.resumable or row.item.segments:
            return tr("word.yes")
        return tr("word.no") if row.no_resume else tr("word.unknown")

    def _show_notice(self, row: Row) -> None:
        item = row.item
        item_id = item.id
        if item.error_code == ErrorCode.LINK_EXPIRED:
            text, slot = tr("action.new_link"), lambda: self.new_link.emit(item_id)
            self.notice.say(status_text(row), "error", text, slot)
        elif item.status is Status.FAILED:
            broken = item.error_code in (ErrorCode.CHECKSUM, ErrorCode.FILE_CHANGED)
            if item.done_bytes and item.resumable and not broken:
                text, slot = tr("action.resume"), lambda: self.resume.emit(item_id)
            else:
                text, slot = tr("action.restart"), lambda: self.restart.emit(item_id)
            self.notice.say(status_text(row), "error", text, slot)
        elif item.error_text:
            self.notice.say(tr_error(item.error_text), "warn")
        elif row.scan:
            clean, text = row.scan
            kind = {True: "", False: "error", None: "warn"}[clean]
            self.notice.say(tr("scan.clean") if clean else tr_error(text), kind)
        elif row.no_resume and row.active:
            self.notice.say(tr("details.no_resume"), "warn")
        else:
            self.notice.hide()

    def _set(self, name: str, text: str) -> None:
        value = self.values[name]
        self._elide(value, text)
        value.setAccessibleName(f"{self.captions[name].text()}: {text}")
        if name == "status" and self._row:
            role = {Status.FAILED: "error", Status.COMPLETED: "good"}.get(self._row.item.status, "")
            set_role(value, role)

    @staticmethod
    def _elide(widget: QLabel, text: str) -> None:
        shown = widget.fontMetrics().elidedText(
            text, Qt.TextElideMode.ElideMiddle, max(60, widget.width())
        )
        widget.setText(shown)
        widget.setToolTip(plain_tip(text) if shown != text else "")

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if self._row:
            self.show_row(self._row)
