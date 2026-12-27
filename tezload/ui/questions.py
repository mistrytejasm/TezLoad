"""Short questions about downloads."""

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLineEdit, QSpinBox, QWidget

from tezload.core.models import Download, DuplicateInfo, OnDuplicate, Status
from tezload.ipc.protocol import ProtocolError, check_url
from tezload.ui.bridge import readable
from tezload.ui.controller import Controller, full_path
from tezload.ui.i18n import tr, tr_error
from tezload.ui.model import shown_name
from tezload.ui.patterns import with_scheme
from tezload.ui.widgets import Dialog, Question, add_field, button, form, label


def ask_duplicate(
    parent: QWidget,
    name: str,
    found: DuplicateInfo,
    slot: Callable[[OnDuplicate | None], None],
) -> Question:
    """Only offers what makes sense here. None means: back to the form."""
    choices = [
        ("cancel", tr("button.back"), ""),
        (OnDuplicate.SKIP.value, tr("duplicate.skip"), ""),
    ]
    if found.file_exists:
        choices.append((OnDuplicate.OVERWRITE.value, tr("duplicate.overwrite"), "danger"))
    in_list = found.download_id is not None
    if in_list:
        choices.append((OnDuplicate.RESUME.value, tr("duplicate.resume"), ""))
    choices.append((OnDuplicate.RENAME.value, tr("duplicate.rename"), "primary"))
    text = tr("duplicate.in_list") if in_list else tr("duplicate.file_exists")
    details = f"{name}\n{tr('duplicate.file_exists')}" if in_list and found.file_exists else name
    question = Question(tr("duplicate.title"), text, choices, parent, details=details)
    question.answered.connect(lambda key, _: slot(None if key == "cancel" else OnDuplicate(key)))
    question.setWindowModality(Qt.WindowModality.WindowModal)
    question.present()
    return question


def ask_file_changed(control: Controller, item: Download, parent: QWidget | None) -> Question:
    question = Question(
        tr("changed.title"),
        tr("changed.text"),
        [
            ("remove", tr("changed.cancel"), "danger"),
            ("cancel", tr("changed.later"), ""),
            ("restart", tr("changed.restart"), "primary"),
        ],
        parent,
        details=shown_name(item),
    )

    def answer(key: str, _checked: bool) -> None:
        if key == "restart":
            control.restart([item.id])
        elif key == "remove":
            control.remove([item.id])

    question.answered.connect(answer)
    return question


def ask_remove(
    control: Controller, items: list[Download], parent: QWidget, everything: bool = False
) -> Question:
    """Deleting files is a second, separate choice, and it is never on by default."""
    finished = sum(item.status is Status.COMPLETED for item in items)
    unfinished = any(item.status is not Status.COMPLETED for item in items)
    text = tr("remove.one") if len(items) == 1 else tr("remove.many", count=len(items))
    if everything:
        text = tr("remove.all", count=len(items))
    box = tr("remove.delete_file")
    if len(items) > 1:
        box = tr("remove.delete_files", count=finished)
    # The full place, because an imported list can name any file on this PC.
    lines = [
        full_path(item) if item.status is Status.COMPLETED else shown_name(item)
        for item in items
        if len(items) == 1 or item.status is Status.COMPLETED
    ]
    details = "\n".join([*lines[:8], *(["…"] if len(lines) > 8 else [])])
    if unfinished:
        details = f"{details}\n{tr('remove.unfinished')}".strip()
    question = Question(
        tr("remove.title"),
        text,
        [("cancel", tr("button.cancel"), ""), ("remove", tr("remove.button"), "danger")],
        parent,
        check=box if finished else "",
        details=details,
    )

    def answer(key: str, delete: bool) -> None:
        if key == "remove":
            control.remove([item.id for item in items], delete and finished > 0)

    question.answered.connect(answer)
    question.setWindowModality(Qt.WindowModality.WindowModal)
    question.present()
    return question


class RefreshLinkDialog(Dialog):
    """The link does not work any more. A new link to the same file continues the download."""

    def __init__(self, control: Controller, item: Download, parent: QWidget | None = None):
        super().__init__(control.bridge, tr("refresh.title"), parent)
        self.item_id = item.id
        self.setMinimumWidth(560)
        self.body.addWidget(label(shown_name(item), "heading"))
        self.body.addWidget(label(tr("refresh.text")))
        self.url = QLineEdit(placeholderText="https://")
        fields = form()
        add_field(fields, tr("refresh.link"), self.url)
        self.body.addLayout(fields)
        self.body.addStretch(1)
        self.ok = button(tr("refresh.button"), self.send, "primary")
        self.ok.setDefault(True)
        self.footer(None, button(tr("button.cancel"), self.reject), self.ok)
        self.url.setFocus()

    def send(self) -> None:
        url = with_scheme(self.url.text())
        try:
            check_url(url)
        except ProtocolError as err:
            self.show_error(tr_error(err.message))
            return
        self.ok.setEnabled(False)
        self.clear_error()
        self.ask("refresh_link", self.item_id, url, then=lambda _: self.accept(), fail=self._failed)

    def _failed(self, err: BaseException) -> None:
        self.ok.setEnabled(True)
        self.show_error(readable(err))


class SpeedLimitDialog(Dialog):
    """For one or more downloads, or for all of them together."""

    def __init__(
        self,
        title: str,
        rate: int | None,
        slot: Callable[[int | None], None],
        parent: QWidget | None = None,
        details: str = "",
    ):
        super().__init__(None, title, parent)
        self.setMinimumWidth(380)
        self._slot = slot
        self.body.addWidget(label(title, "heading"))
        if details:
            self.body.addWidget(label(details))
        self.box = limit_box(rate)
        fields = form()
        add_field(fields, tr("limit.label"), self.box)
        self.body.addLayout(fields)
        self.body.addWidget(label(tr("limit.zero"), "muted"))
        self.body.addStretch(1)
        ok = button(tr("button.save"), self._save, "primary")
        ok.setDefault(True)
        self.footer(None, button(tr("button.cancel"), self.reject), ok)
        self.box.setFocus()
        self.box.selectAll()

    def _save(self) -> None:
        self._slot(limit_value(self.box))
        self.accept()


def limit_box(rate: int | None) -> QSpinBox:
    box = QSpinBox(minimum=0, maximum=10_000_000, singleStep=100, suffix=" KB/s")
    box.setSpecialValueText(tr("limit.none"))
    box.setValue(round((rate or 0) / 1024))
    return box


def limit_value(box: QSpinBox) -> int | None:
    return box.value() * 1024 or None
