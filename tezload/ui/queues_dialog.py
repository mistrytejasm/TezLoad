"""Queues and their timetable, and the 60 second countdown before the PC sleeps or shuts down."""

import datetime as dt
from dataclasses import replace

from PySide6.QtCore import QDate, QSize, Qt, QTime
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDateEdit,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QRadioButton,
    QScrollArea,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from tezload.core.models import MAIN_QUEUE, AfterAction, Queue, Schedule
from tezload.ui.bridge import readable
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr
from tezload.ui.sidebar import queue_name
from tezload.ui.widgets import (
    Dialog,
    add_field,
    button,
    choose,
    combo,
    confirm,
    form,
    label,
    named,
    row,
)


class ListEditor(Dialog):
    """A list on the left and a form on the right. Changes are kept until Save is pressed."""

    save_name = delete_name = ""

    def __init__(self, control: Controller, title: str, parent: QWidget | None):
        super().__init__(control.bridge, title, parent)
        self.control = control
        self.drafts: list = []
        self.originals: dict[int, object] = {}
        self._current = -1
        self._saving = 0
        self.list = QListWidget()
        named(self.list, title)
        self.list.setFixedWidth(210)
        self.new = button(tr("button.new"), self.add_new, icon="add")
        self.delete = button(tr("button.delete"), self.ask_delete, icon="trash")
        left = QVBoxLayout()
        left.addWidget(self.list, 1)
        left.addLayout(row(self.new, self.delete))
        self.panel = QWidget()
        scroll = QScrollArea(widgetResizable=True)
        scroll.setWidget(self.panel)
        self.body.addLayout(row(left, scroll, stretch=1), 1)
        self.build_form()
        self.save = button(tr("button.save"), self.save_all, "primary")
        self.save.setDefault(True)
        self.footer(None, button(tr("button.cancel"), self.reject), self.save)
        self.list.currentRowChanged.connect(self._picked)

    # Filled in by the two editors below.
    def build_form(self) -> None: ...
    def show_draft(self, draft) -> None: ...
    def read_draft(self, draft): ...
    def problem(self, draft) -> str: ...
    def title_of(self, draft) -> str: ...
    def new_draft(self): ...
    def can_delete(self, draft) -> bool: ...

    def start_with(self, items: list, wanted_id: int | None) -> None:
        self.drafts = [replace(item) for item in items]
        self.originals = {item.id: replace(item) for item in items}
        self._fill(max(0, next((i for i, d in enumerate(items) if d.id == wanted_id), 0)))

    def _fill(self, place: int) -> None:
        self._current = -1
        self.list.blockSignals(True)
        self.list.clear()
        for draft in self.drafts:
            line = QListWidgetItem(self.title_of(draft))
            line.setSizeHint(QSize(0, 34))
            self.list.addItem(line)
        self.list.blockSignals(False)
        self.panel.setEnabled(bool(self.drafts))
        self.delete.setEnabled(False)
        if self.drafts:
            self.list.setCurrentRow(min(place, len(self.drafts) - 1))

    def _keep(self) -> None:
        """Copy the form into the draft that is shown now."""
        if 0 <= self._current < len(self.drafts):
            draft = self.read_draft(self.drafts[self._current])
            self.drafts[self._current] = draft
            self.list.item(self._current).setText(self.title_of(draft))

    def _picked(self, place: int) -> None:
        self._keep()
        self._current = place
        if place >= 0:
            self.show_draft(self.drafts[place])
            self.delete.setEnabled(self.can_delete(self.drafts[place]))

    def add_new(self) -> None:
        self._keep()
        self.drafts.append(self.new_draft())
        self._fill(len(self.drafts) - 1)
        self.name.setFocus()
        self.name.selectAll()

    def ask_delete(self) -> None:
        if self._current < 0:
            return
        draft = self.drafts[self._current]
        if draft.id is None:
            self._deleted(draft)
            return
        confirm(
            self,
            tr("button.delete"),
            tr("delete.question", name=self.title_of(draft)),
            tr("button.delete"),
            lambda: self.ask(self.delete_name, draft.id, then=lambda _: self._deleted(draft)),
            details=tr("delete.keeps_downloads"),
        )

    def _deleted(self, draft) -> None:
        if draft in self.drafts:
            place = self.drafts.index(draft)
            self.drafts.remove(draft)
            self._fill(max(0, place - 1))

    def save_all(self) -> None:
        self._keep()
        names = [draft.name.casefold() for draft in self.drafts]
        for place, draft in enumerate(self.drafts):
            problem = self.problem(draft)
            if names.index(draft.name.casefold()) < place:  # the later one is the new one
                problem = tr("editor.same_name")
            if problem:
                self.list.setCurrentRow(place)
                self.show_error(problem)
                return
        self.clear_error()
        changed = [d for d in self.drafts if d.id is None or d != self.originals.get(d.id)]
        if not changed:
            self.accept()
            return
        self.save.setEnabled(False)
        self._saving = len(changed)
        for draft in changed:
            self.ask(
                self.save_name,
                draft,
                then=lambda new_id, draft=draft: self._saved(draft, new_id),
                fail=self._failed,
            )

    def _saved(self, draft, new_id: int) -> None:
        draft.id = new_id  # so a second try after an error does not add it twice
        self.originals[new_id] = replace(draft)
        self._saving -= 1
        if self._saving == 0:
            self.accept()

    def _failed(self, err: BaseException) -> None:
        self.save.setEnabled(True)
        self.show_error(readable(err))


class QueuesDialog(ListEditor):
    save_name, delete_name = "save_queue", "delete_queue"

    def __init__(self, control: Controller, queue_id: int | None = None, parent=None):
        super().__init__(control, tr("queues.title"), parent)
        self.resize(760, 560)
        self.start_with(control.queues, queue_id)
        control.queue_running.connect(self._show_running)

    def build_form(self) -> None:
        fields = form()
        outer = QVBoxLayout(self.panel)
        outer.setContentsMargins(8, 0, 8, 0)
        outer.addLayout(fields)
        self.name = QLineEdit(maxLength=80)
        add_field(fields, tr("queues.name"), self.name)
        self.active = QSpinBox(minimum=1, maximum=50)
        add_field(fields, tr("queues.max_active"), self.active)
        self.state = label()
        self.run = button(tr("queue.start"), lambda: self._run(True), icon="play")
        self.halt = button(tr("queue.stop"), lambda: self._run(False), icon="pause")
        fields.addRow(label(tr("queues.now"), wrap=False), row(self.state, self.run, self.halt))

        outer.addSpacing(8)
        outer.addWidget(label(tr("queues.schedule"), "heading"))
        self.scheduled = QCheckBox(tr("queues.use_schedule"))
        outer.addWidget(self.scheduled)
        self.times = QWidget()
        times = form()
        times.setContentsMargins(26, 0, 0, 0)
        self.times.setLayout(times)
        self.start_time = QTimeEdit(displayFormat="HH:mm")
        add_field(times, tr("queues.start_at"), self.start_time)
        self.has_stop = QCheckBox(tr("queues.stop_at"))
        self.stop_time = QTimeEdit(displayFormat="HH:mm")
        named(self.stop_time, tr("queues.stop_at"), tr("queues.stop_next_day"))
        times.addRow(self.has_stop, self.stop_time)
        self.weekly = QRadioButton(tr("queues.weekly"))
        self.once = QRadioButton(tr("queues.once"))
        self.repeat = QButtonGroup(self)
        self.repeat.addButton(self.weekly)
        self.repeat.addButton(self.once)
        self.days = [QCheckBox(tr(f"day.{number}")) for number in range(7)]
        times.addRow(self.weekly)
        days = row(*self.days, None)
        days.setContentsMargins(26, 0, 0, 0)
        days.setSpacing(2)
        times.addRow(days)
        self.date = QDateEdit(calendarPopup=True, displayFormat="yyyy-MM-dd")
        named(self.date, tr("queues.once"))
        times.addRow(self.once, self.date)
        outer.addWidget(self.times)

        outer.addSpacing(8)
        outer.addWidget(label(tr("queues.after"), "heading"))
        self.after = combo(
            [(tr("after.none"), None), *((tr(f"after.{a}"), a) for a in AfterAction)]
        )
        named(self.after, tr("queues.after"))
        outer.addWidget(self.after)
        outer.addWidget(label(tr("queues.after_help"), "muted"))
        outer.addStretch(1)
        for box in (self.scheduled, self.has_stop, self.weekly, self.once):
            box.toggled.connect(self._enable)

    def _enable(self) -> None:
        self.times.setEnabled(self.scheduled.isChecked())
        on = self.scheduled.isChecked()
        self.stop_time.setEnabled(on and self.has_stop.isChecked())
        for day in self.days:
            day.setEnabled(on and self.weekly.isChecked())
        self.date.setEnabled(on and self.once.isChecked())

    def _show_running(self) -> None:
        if self._current < 0:
            return
        queue_id = self.drafts[self._current].id
        running = queue_id in self.control.running
        self.state.setText(tr("queue.is_running") if running else tr("queue.is_stopped"))
        self.run.setEnabled(queue_id is not None and not running)
        self.halt.setEnabled(queue_id is not None and running)

    def _run(self, start: bool) -> None:
        self.ask("start_queue" if start else "stop_queue", self.drafts[self._current].id)

    def title_of(self, draft: Queue) -> str:
        return queue_name(draft)

    def new_draft(self) -> Queue:
        used = {draft.name for draft in self.drafts}
        number = next(n for n in range(1, 10_000) if tr("queues.new_name", n=n) not in used)
        return Queue(tr("queues.new_name", n=number))

    def can_delete(self, draft: Queue) -> bool:
        return draft.id != MAIN_QUEUE

    def show_draft(self, draft: Queue) -> None:
        self.name.setText(self.title_of(draft))
        self.name.setEnabled(draft.id != MAIN_QUEUE)
        self.active.setValue(draft.max_active)
        plan = draft.schedule or Schedule("22:00", days=list(range(7)))
        self.scheduled.setChecked(draft.schedule is not None)
        self.start_time.setTime(QTime.fromString(plan.start, "HH:mm"))
        self.has_stop.setChecked(plan.stop is not None)
        self.stop_time.setTime(QTime.fromString(plan.stop or "07:00", "HH:mm"))
        self.weekly.setChecked(plan.date is None)
        self.once.setChecked(plan.date is not None)
        for number, day in enumerate(self.days):
            day.setChecked(number in plan.days)
        date = QDate.fromString(plan.date, "yyyy-MM-dd") if plan.date else QDate.currentDate()
        self.date.setDate(date)
        choose(self.after, draft.after_action)
        self._enable()
        self._show_running()

    def read_draft(self, draft: Queue) -> Queue:
        plan = None
        if self.scheduled.isChecked():
            once = self.once.isChecked()
            plan = Schedule(
                start=self.start_time.time().toString("HH:mm"),
                stop=self.stop_time.time().toString("HH:mm") if self.has_stop.isChecked() else None,
                days=[] if once else [n for n, day in enumerate(self.days) if day.isChecked()],
                date=self.date.date().toString("yyyy-MM-dd") if once else None,
            )
        after = self.after.currentData()  # Qt gives back plain text instead of the enum
        name = draft.name if draft.id == MAIN_QUEUE else self.name.text().strip()
        return replace(
            draft,
            name=name,
            max_active=self.active.value(),
            schedule=plan,
            after_action=AfterAction(after) if after else None,
        )

    def problem(self, draft: Queue) -> str:
        if not draft.name:
            return tr("editor.no_name")
        plan = draft.schedule
        if plan and plan != getattr(self.originals.get(draft.id), "schedule", None):
            if plan.date is None and not plan.days:
                return tr("queues.no_days")
            if plan.stop == plan.start:
                return tr("queues.same_time")
            now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
            if plan.date and f"{plan.date} {plan.start}" <= now:
                return tr("queues.past")
        return ""


class FinishDialog(Dialog):
    """Counts down before the app closes or the PC sleeps or shuts down."""

    def __init__(self, control: Controller, action: AfterAction, seconds: int, parent=None):
        super().__init__(control.bridge, tr("finish.title"), parent)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        # Over everything, so an open question can never block its Cancel button.
        self.setWindowModality(Qt.WindowModality.ApplicationModal)
        self.setMinimumWidth(480)
        self._over = False
        center = Qt.AlignmentFlag.AlignCenter
        self.text = label(tr(f"finish.{action}"), "heading")
        self.number = label("", "big")
        for widget in (self.text, self.number):
            widget.setAlignment(center)
            self.body.addWidget(widget)
        self.stop = button(tr("button.cancel"), self.reject, "huge")
        named(self.stop, tr("finish.cancel"))
        self.stop.setDefault(True)
        self.body.addWidget(self.stop, 0, center)
        self.show_seconds(seconds)
        self.stop.setFocus()

    def show_seconds(self, seconds: int | None) -> None:
        """None means that it was cancelled, 0 that it happens now."""
        if not seconds:
            self._over = True
            self.accept()
            return
        self.number.setText(str(seconds))
        self.number.setAccessibleName(tr("finish.seconds", count=seconds))

    def done(self, result: int) -> None:
        if not self._over:  # the button, Esc and the close button all cancel
            self._over = True
            self.bridge.call("cancel_finish")
        super().done(result)
