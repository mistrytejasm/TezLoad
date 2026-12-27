"""Many links at once: typed patterns, pasted text, a text file, or links from a web page."""

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QPlainTextEdit, QWidget

from tezload.core.events import ChooseLinks
from tezload.core.models import MAIN_QUEUE, RequestContext
from tezload.ui import system
from tezload.ui.bridge import readable
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr
from tezload.ui.link_list import LinkList
from tezload.ui.patterns import MAX_LINKS, read_links
from tezload.ui.sidebar import queue_name
from tezload.ui.widgets import Dialog, button, combo, label, named, pick_open_file, row


class LinksDialog(Dialog):
    """The shared lower part: the list, the queue and the Add button."""

    def __init__(self, control: Controller, title: str, parent: QWidget | None = None):
        super().__init__(control.bridge, title, parent)
        self.control = control
        self.context: RequestContext | None = None
        self.queue = combo([(queue_name(q), q.id) for q in control.queues], MAIN_QUEUE)
        named(self.queue, tr("add.queue"))
        self.start = QCheckBox(tr("batch.start"))
        self.start.setChecked(True)
        self.add = button(tr("batch.add"), self.submit, "primary", "add")
        self.cancel = button(tr("button.cancel"), self.reject)

    def finish_layout(self, links: LinkList) -> None:
        self.links = links
        links.changed.connect(self._count)
        caption = label(tr("add.queue"), wrap=False)
        caption.setBuddy(self.queue)
        self.footer(self.cancel, None, caption, self.queue, self.start, self.add)
        self._count()

    def _count(self) -> None:
        count = len(self.links.model.chosen())
        self.add.setText(tr("batch.add_count", count=count) if count else tr("batch.add"))
        self.add.setEnabled(count > 0)

    def submit(self) -> None:
        self.add.setEnabled(False)
        self.clear_error()
        queue_id = self.queue.currentData()
        self.ask(
            "add_many",
            self.links.urls(),
            queue_id,
            self.context,
            then=lambda _: self._added(queue_id),
            fail=self._failed,
        )

    def _failed(self, err: BaseException) -> None:
        self.add.setEnabled(True)
        self.show_error(readable(err))

    def _added(self, queue_id: int) -> None:
        if self.start.isChecked():
            self.bridge.call("start_queue", queue_id)
        self.accept()


class BatchDialog(LinksDialog):
    def __init__(self, control: Controller, text: str = "", parent: QWidget | None = None):
        super().__init__(control, tr("batch.title"), parent)
        self.resize(780, 620)
        self.body.addWidget(label(tr("batch.help"), "muted"))
        self.text = QPlainTextEdit()
        self.text.setPlaceholderText("https://example.com/photo[01-20].jpg")
        self.text.setTabChangesFocus(True)
        self.text.setMinimumHeight(110)
        self.text.setMaximumHeight(170)
        named(self.text, tr("batch.links"), tr("batch.help"))
        self.body.addWidget(self.text)
        self.import_button = button(tr("batch.import"), self._import, icon="document")
        self.message = label("", "muted")
        self.body.addLayout(row(self.import_button, self.message, stretch=1))
        links = LinkList()
        self.body.addWidget(links, 1)
        self.finish_layout(links)
        self._timer = QTimer(self, singleShot=True, interval=300, timeout=self.read)
        self.text.textChanged.connect(self._timer.start)
        if text:
            self.text.setPlainText(text)
            self.read()
        self.text.setFocus()

    def read(self) -> None:
        self._timer.stop()
        found = read_links(self.text.toPlainText())
        self.links.set_urls(found.urls)
        parts = []
        if found.too_many:
            parts.append(tr("batch.too_many", limit=MAX_LINKS))
        if found.bad_lines:
            parts.append(tr("batch.bad_lines", count=found.bad_lines))
        self.message.setText(" ".join(parts))

    def _import(self) -> None:
        path = pick_open_file(
            self, tr("batch.import"), f"{tr('files.text')} (*.txt);;{tr('files.all')} (*)"
        )
        if path:
            self.bridge.run(
                system.read_text,
                path,
                then=self._imported,
                fail=lambda err: self.show_error(readable(err)),
                owner=self,
            )

    def _imported(self, text: str) -> None:
        old = self.text.toPlainText().rstrip()
        self.text.setPlainText(f"{old}\n{text}" if old else text)
        self.read()


class ChooseLinksDialog(LinksDialog):
    """The browser sent the links of a page. Nothing is added before the user says so."""

    def __init__(self, control: Controller, event: ChooseLinks, parent: QWidget | None = None):
        super().__init__(control, tr("choose.title"), parent)
        self.resize(820, 600)
        self.context = event.context
        self.body.addWidget(label(tr("choose.help"), "muted"))
        links = LinkList(("links.name", "links.text", "links.address"))
        links.set_urls([url for url, _ in event.links], [text for _, text in event.links])
        self.body.addWidget(links, 1)
        self.finish_layout(links)
