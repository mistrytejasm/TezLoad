"""One form for three jobs: add a link, confirm a download from the browser, edit a download."""

import re
from dataclasses import replace

from PySide6.QtCore import QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QCheckBox, QFormLayout, QLineEdit, QSpinBox, QWidget

from tezload.core.models import (
    MAIN_QUEUE,
    Credentials,
    Download,
    DuplicateInfo,
    ErrorCode,
    LinkInfo,
    OnDuplicate,
    RequestContext,
    Status,
)
from tezload.ipc.protocol import ProtocolError, check_url
from tezload.ui import formats, formatting
from tezload.ui.bridge import readable
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr, tr_error
from tezload.ui.model import is_private
from tezload.ui.patterns import extension_of, is_full_folder, name_of, site_of, with_scheme
from tezload.ui.questions import ask_duplicate
from tezload.ui.sidebar import queue_name
from tezload.ui.widgets import (
    Dialog,
    FolderEdit,
    add_field,
    button,
    choose,
    combo,
    form,
    label,
    named,
    row,
    set_role,
)

MAX_CONNECTIONS = 32
_HASH = re.compile(r"(?:(?:md5:)?[0-9a-f]{32}|(?:sha256:)?[0-9a-f]{64})", re.I)


class AddDialog(Dialog):
    def __init__(self, control: Controller, url: str = "", parent: QWidget | None = None):
        super().__init__(control.bridge, tr("add.title"), parent)
        self.control = control
        self.item: Download | None = None  # set when confirming or editing
        self.mode = "add"
        self._info: LinkInfo | None = None
        self._checking = None
        self._checked_url = ""
        self._name_edited = self._folder_edited = self._category_edited = False
        self.answered = False  # confirm mode: the engine got its answer
        self._starts: int | None = None  # the download that begins with the answer
        self.quiet = False  # confirm mode: close without refusing
        self.setMinimumWidth(620)
        self._build()
        self._timer = QTimer(self, singleShot=True, interval=700, timeout=self.check)
        if url:
            self.url.setText(url)
            self.check()

    # ---- building ----

    def _build(self) -> None:
        self.url = QLineEdit(placeholderText="https://")
        self.url.textEdited.connect(self._url_edited)
        self.url.returnPressed.connect(self.check)
        self.again = button(tr("add.check"), self.check)
        self.facts = label(tr("add.paste_link"), "muted")
        self.video = button(tr("add.look_for_video"), self._to_video, icon="video")
        self.video.hide()
        self.quality = label("")
        self.quality.setWordWrap(False)  # a second line would be cut off
        self.name = QLineEdit()
        self.name.textEdited.connect(self._name_was_edited)
        self.folder = FolderEdit(self.control.folder_for(None))
        self.folder.edited.connect(self._folder_was_edited)
        self.category = combo(
            [(tr("category.none"), None), *((c.name, c.id) for c in self.control.categories)]
        )
        self.category.activated.connect(self._category_picked)
        self.queue = combo([(queue_name(q), q.id) for q in self.control.queues], MAIN_QUEUE)

        fields = form()
        link = QWidget()
        link.setLayout(row(self.url, self.again, stretch=0))
        add_field(fields, tr("add.link"), link, self.url)
        fields.addRow("", row(self.facts, self.video, stretch=0))
        add_field(fields, tr("video.quality"), self.quality)
        fields.setRowVisible(self.quality, False)
        self._fields = fields
        add_field(fields, tr("add.name"), self.name)
        add_field(fields, tr("add.folder"), self.folder, self.folder.edit)
        add_field(fields, tr("add.category"), self.category)
        add_field(fields, tr("add.queue"), self.queue)
        self.body.addLayout(fields)

        self.more = button(tr("add.more"), self._toggle_more, kind="flat", icon="down")
        self.more.setCheckable(True)
        self.body.addLayout(row(self.more, None))
        self.extra = QWidget()
        extra = form()
        self.extra.setLayout(extra)
        self.connections = QSpinBox(minimum=1, maximum=MAX_CONNECTIONS)
        self.connections.setValue(self.control.settings.max_connections)
        add_field(extra, tr("add.connections"), self.connections)
        self.checksum = QLineEdit(placeholderText=tr("add.checksum_hint"))
        add_field(extra, tr("add.checksum"), self.checksum)
        self.user = QLineEdit()
        self.password = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        self.remember = QCheckBox(tr("add.remember_login"))
        self.login = QWidget()
        login = form()
        login.setContentsMargins(0, 0, 0, 0)
        self.login.setLayout(login)
        add_field(login, tr("login.user"), self.user)
        add_field(login, tr("login.password"), self.password)
        login.addRow("", self.remember)
        extra.addRow(self.login)
        self._align([fields, extra, login])
        self.extra.hide()
        self.body.addWidget(self.extra)
        self.body.addStretch(1)

        self.cancel = button(tr("button.cancel"), self.reject)
        self.later = button(tr("add.later"), lambda: self.submit(False), icon="clock")
        named(self.later, tr("add.later"), tr("add.later_tip"))
        self.now = button(tr("add.now"), lambda: self.submit(True), "primary", "download")
        self.now.setDefault(True)
        self.footer(self.cancel, None, self.later, self.now)

    @staticmethod
    def _align(forms: list[QFormLayout]) -> None:
        """The same width for all captions, so the fields of the three forms line up."""
        role = QFormLayout.ItemRole.LabelRole
        items = [f.itemAt(place, role) for f in forms for place in range(f.rowCount())]
        captions = [item.widget() for item in items if item and item.widget()]
        width = max(caption.sizeHint().width() for caption in captions)
        for caption in captions:
            caption.setMinimumWidth(width)

    @classmethod
    def for_confirm(
        cls, control: Controller, item: Download, info: LinkInfo, parent=None, checking=False
    ):
        """The browser sent this download, and the engine waits for an answer."""
        self = cls(control, parent=parent)
        self.mode, self.item = "confirm", item
        self._fill(item)
        self.setWindowTitle(tr("add.from_browser"))
        self.late_info(info)
        if checking:
            self._say(tr("add.checking"))
        self.remember.setChecked(True)
        self.remember.setEnabled(False)  # confirm() cannot carry a login, so it must be saved
        if info.formats:
            self._show_video(info)
        if is_private(item):  # saving a login would leave a trace of the site
            self.login.hide()
        self.cancel.setText(tr("add.refuse"))
        return self

    def late_info(self, info: LinkInfo) -> None:
        """Shows the size. What the user has typed or picked stays."""
        self._show_info(replace_info(info, self.item))

    def _show_video(self, info: LinkInfo) -> None:
        text = formats.describe(info.formats, info.convert_audio)
        self.quality.setText(text)
        self.quality.setAccessibleName(text)  # else a screen reader only says "Quality"
        self._fields.setRowVisible(self.quality, True)
        self.more.hide()  # connections and checksums are for plain files

    @classmethod
    def for_edit(cls, control: Controller, item: Download, parent=None):
        self = cls(control, parent=parent)
        self.mode, self.item = "edit", item
        self._fill(item)
        self.setWindowTitle(tr("add.edit_title"))
        self.facts.setText(tr("add.size", size=formatting.size(item.total_bytes)))
        self.login.hide()
        self.later.hide()
        if item.status is Status.COMPLETED:  # the file stays where it is
            self._folder_edited = True
            for widget in (self.name, self.folder, self.connections, self.checksum):
                widget.setEnabled(False)
        self.now.setText(tr("button.save"))
        self.now.setIcon(QIcon())
        return self

    def _fill(self, item: Download) -> None:
        self.url.setText(item.url)
        self.url.setCursorPosition(0)
        self.url.setReadOnly(True)
        self.again.hide()
        self.name.setText(item.file_name)
        self.name.setPlaceholderText(name_of(item.url))
        self.folder.set_path(item.save_dir)
        choose(self.category, item.category_id)
        choose(self.queue, item.queue_id or MAIN_QUEUE)
        self.connections.setValue(item.max_connections)
        self.checksum.setText(item.checksum or "")

    # ---- the user changes something ----

    def _toggle_more(self) -> None:
        self.extra.setVisible(self.more.isChecked())
        self.adjustSize()

    def _open_more(self) -> None:
        self.more.setChecked(True)
        self._toggle_more()

    def _name_was_edited(self) -> None:
        self._name_edited = True

    def _folder_was_edited(self) -> None:
        self._folder_edited = True

    def _category_picked(self) -> None:
        self._category_edited = True
        if not self._folder_edited:
            category = self.control.category(self.category.currentData())
            self.folder.set_path(self.control.folder_for(category))

    def _url_edited(self) -> None:
        self._info = None
        self.video.hide()
        self.clear_error()
        self._stop_check()
        self._timer.start()

    # ---- checking the link ----

    def _login(self) -> Credentials | None:
        user = self.user.text().strip()
        return Credentials(user, self.password.text()) if user else None

    def _stop_check(self) -> None:
        if self._checking:
            self._checking.cancel()
            self._checking = None

    def check(self) -> None:
        """Ask the server for the name and size. The user may continue without waiting."""
        self._timer.stop()
        self._stop_check()
        if self.mode != "add":
            return
        url = with_scheme(self.url.text())
        try:
            check_url(url)
        except ProtocolError as err:
            if url:
                self._say(tr_error(err.message), "error")
            return
        self.clear_error()
        self._guess(url)
        self._say(tr("add.checking"))
        self._checked_url = url
        self._checking = self.ask(
            "check_link",
            url,
            RequestContext(credentials=self._login()),
            then=self._show_info,
            fail=self._check_failed,
        )

    def _guess(self, url: str) -> None:
        name = name_of(url)
        if not self._name_edited:
            self.name.setText(name)
        category = self.control.category_for(extension_of(name))
        self._use_category(category.id if category else None, self.control.folder_for(category))

    def _use_category(self, category_id: int | None, folder: str) -> None:
        if not self._category_edited:
            choose(self.category, category_id)
            if not self._folder_edited:
                self.folder.set_path(folder)

    def _say(self, text: str, role: str = "muted") -> None:
        self.facts.setText(text)
        set_role(self.facts, role)

    def _show_info(self, info: LinkInfo) -> None:
        self._checking = None
        self._info = info
        if not self._name_edited:
            self.name.setText(info.file_name)
        self._use_category(info.category_id, info.save_dir)
        guess = info.convert_audio or any(f.size_is_guess for f in info.formats)
        size = tr("add.size_about" if guess else "add.size", size=formatting.size(info.size))
        if info.size is None:
            size = tr("add.size_unknown")
        resume = tr("add.can_resume") if info.resumable else tr("add.cannot_resume")
        self._say(f"{size} · {resume}")
        page = extension_of(info.file_name) in ("html", "htm")
        self.video.setVisible(page and self.mode == "add")

    def _check_failed(self, err: BaseException) -> None:
        self._checking = None
        self._say(readable(err), "error")
        if getattr(err, "code", None) == ErrorCode.AUTH:
            self._open_more()
            self.user.setFocus()

    def _to_video(self) -> None:
        self.control.video_wanted.emit(with_scheme(self.url.text()))
        self.reject()

    # ---- sending ----

    def submit(self, start_now: bool) -> None:
        url = with_scheme(self.url.text())
        name, folder = self.name.text().strip(), self.folder.path()
        checksum = self.checksum.text().strip().lower()
        if self.mode == "add":
            try:
                check_url(url)
            except ProtocolError as err:
                self._refuse(tr_error(err.message), self.url)
                return
        if not name and not (self.item and not self.item.file_name):
            name = name_of(url)  # an open name may stay open: the server will give it
        if not is_full_folder(folder):
            self._refuse(tr("add.bad_folder"), self.folder.edit)
            return
        if checksum and not _HASH.fullmatch(checksum):
            self._open_more()
            self._refuse(tr("add.bad_checksum"), self.checksum)
            return
        changes = {
            "file_name": name,
            "save_dir": folder,
            "category_id": self.category.currentData(),
            "queue_id": self.queue.currentData(),
            "max_connections": self.connections.value(),
            "checksum": checksum or None,
        }
        self.clear_error()
        self._stop_check()
        if self.item:
            item = replace(self.item, **changes)
        else:
            item = Download(url=url, **changes)
        self._set_busy(True)
        if self.mode == "edit":
            self.ask("edit", item, then=self._sent, fail=self._send_failed)
            return
        self.ask(
            "check_duplicate",
            url,
            folder,
            name,
            then=lambda found: self._duplicate_checked(found, item, start_now),
            fail=self._send_failed,
        )

    def _refuse(self, text: str, field: QWidget) -> None:
        self.show_error(text)
        field.setFocus()

    def _set_busy(self, busy: bool) -> None:
        for widget in (self.now, self.later):
            widget.setEnabled(not busy)

    def _duplicate_checked(self, found: DuplicateInfo, item: Download, start_now: bool) -> None:
        if self.item and found.download_id == self.item.id:  # it found the waiting one itself
            found = DuplicateInfo(None, found.file_exists)
        if not found:
            self._send(item, start_now, OnDuplicate.RENAME)
            return

        def chosen(answer: OnDuplicate | None) -> None:
            if answer is None:
                self._set_busy(False)
            elif answer is OnDuplicate.SKIP:
                self.reject()
            else:
                if answer is OnDuplicate.RESUME:
                    self._starts = found.download_id
                self._send(item, start_now, answer)

        ask_duplicate(self, item.file_name, found, chosen)

    def _send(self, item: Download, start_now: bool, on_duplicate: OnDuplicate) -> None:
        login = self._login()
        if login and self.remember.isChecked():
            # Saved first, so the download can already use it.
            self.ask(
                "save_login",
                site_of(item.url),
                login,
                then=lambda _: self._add(item, start_now, on_duplicate, login),
                fail=self._send_failed,
            )
        else:
            self._add(item, start_now, on_duplicate, login)

    def _add(self, item, start_now, on_duplicate, login) -> None:
        if self.mode == "confirm":
            args = ("confirm", item, start_now, on_duplicate)
        else:
            args = ("add", item, RequestContext(credentials=login), start_now, on_duplicate)
        self.ask(*args, then=lambda new: self._started(new, start_now), fail=self._send_failed)

    def _started(self, new: int | None, start_now: bool) -> None:
        """`new` is the ID of an added download. One from the browser is known already."""
        item_id = self._starts or (self.item.id if self.item else new)
        self._sent(new)
        if start_now and item_id is not None:
            self.control.started.emit(item_id)

    def _sent(self, _result) -> None:
        self.answered = True
        self.accept()

    def _send_failed(self, err: BaseException) -> None:
        self._set_busy(False)
        self.show_error(readable(err))

    def close_quietly(self) -> None:
        """The download is already gone, so there is nothing to refuse."""
        self.quiet = True
        self.reject()

    def done(self, result: int) -> None:
        self._timer.stop()
        self._stop_check()
        if self.mode == "confirm" and not self.answered and not self.quiet:
            self.answered = True
            self.control.remove([self.item.id])
        super().done(result)


def replace_info(info: LinkInfo, item: Download) -> LinkInfo:
    """Keep the category that the engine saved when the check did not give one."""
    return replace(info, category_id=info.category_id or item.category_id)
