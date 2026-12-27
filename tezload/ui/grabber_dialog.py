"""Website grabber: follow the links of a site, show the files, download the chosen ones."""

from functools import partial

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QCheckBox, QDoubleSpinBox, QLineEdit, QProgressBar, QSpinBox, QWidget

from tezload.core import events as ev
from tezload.core.models import GrabOptions
from tezload.ipc.protocol import ProtocolError, check_url
from tezload.ui.batch_dialog import LinksDialog
from tezload.ui.bridge import readable
from tezload.ui.categories_dialog import read_extensions
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr, tr_error
from tezload.ui.link_list import LinkList, make_link
from tezload.ui.patterns import with_scheme
from tezload.ui.widgets import add_field, button, combo, form, label, named, row, set_role

PRESETS = {
    "images": "jpg, jpeg, png, gif, webp, svg",
    "documents": "pdf, doc, docx, xls, xlsx, ppt, pptx, txt, epub",
    "archives": "zip, rar, 7z, tar, gz",
    "music": "mp3, m4a, flac, wav, ogg, opus",
    "videos": "mp4, mkv, webm, avi, mov",
}


def _stop_later(bridge, future) -> None:
    if not future.cancelled() and not future.exception():
        bridge.call("stop_grab", future.result())


class GrabberDialog(LinksDialog):
    def __init__(self, control: Controller, url: str = "", parent: QWidget | None = None):
        super().__init__(control, tr("grab.title"), parent)
        self.resize(840, 680)
        self.job_id: int | None = None
        self.running = False
        self._stop_wanted = False
        self._early: list = []  # events that arrive before we know our job ID
        self._found: list = []

        self.url = QLineEdit(url, placeholderText="https://")
        self.url.returnPressed.connect(self.start_grab)
        self.kinds = combo(
            [(tr("grab.every_file"), ""), *((tr(f"grab.{k}"), v) for k, v in PRESETS.items())]
        )
        named(self.kinds, tr("grab.types"))
        self.kinds.activated.connect(lambda: self.types.setText(self.kinds.currentData()))
        self.types = QLineEdit(placeholderText=tr("grab.types_hint"))
        self.depth = QSpinBox(minimum=0, maximum=10, value=1)
        self.delay = QDoubleSpinBox(minimum=0.1, maximum=60, singleStep=0.1, suffix=" s")
        self.delay.setValue(0.5)
        self.pages = QSpinBox(minimum=1, maximum=100_000, value=500)
        self.same_site = QCheckBox(tr("grab.same_site"))
        self.same_site.setChecked(True)

        self.form_panel = QWidget()
        fields = form()
        self.form_panel.setLayout(fields)
        add_field(fields, tr("grab.start_page"), self.url)
        types = QWidget()
        types.setLayout(row(self.kinds, self.types, stretch=1))
        add_field(fields, tr("grab.types"), types, self.types)
        depth = label(tr("grab.depth"), wrap=False)
        depth.setBuddy(self.depth)
        named(self.depth, tr("grab.depth"), tr("grab.depth_tip"))
        captions = []
        for text, widget in ((tr("grab.delay"), self.delay), (tr("grab.pages"), self.pages)):
            caption = label(text, wrap=False)
            caption.setBuddy(widget)
            named(widget, text)
            captions += [caption, widget]
        fields.addRow(depth, row(self.depth, *captions, None))
        fields.addRow("", self.same_site)
        self.body.addWidget(self.form_panel)

        self.go = button(tr("grab.start"), self.start_grab, "primary", "search")
        self.go.setDefault(True)
        self.stop = button(tr("grab.stop"), self.stop_grab, "danger", "close")
        self.stop.setEnabled(False)
        self.progress = label(tr("grab.robots"), "muted")
        self.body.addLayout(row(self.go, self.stop, self.progress, stretch=2))
        self.bar = QProgressBar(minimum=0, maximum=0, textVisible=False)
        named(self.bar, tr("grab.title"))
        self.bar.hide()
        self.body.addWidget(self.bar)
        links = LinkList(("links.name", "links.size", "links.address"))
        self.body.addWidget(links, 1)
        self.finish_layout(links)
        self._timer = QTimer(self, singleShot=True, interval=200, timeout=self._show_found)
        control.asked.connect(self._on_event)
        self.url.setFocus()

    def start_grab(self) -> None:
        if self.running:
            return
        url = with_scheme(self.url.text())
        try:
            check_url(url)
        except ProtocolError as err:
            self.show_error(tr_error(err.message))
            return
        self.clear_error()
        options = GrabOptions(
            url=url,
            depth=self.depth.value(),
            extensions=read_extensions(self.types.text()),
            same_site=self.same_site.isChecked(),
            delay=self.delay.value(),
            max_pages=self.pages.value(),
        )
        self.job_id, self._stop_wanted = None, False
        self._early, self._found = [], []
        self.links.model.set_links([])
        self._set_running(True)
        self._say(tr("grab.starting"))
        self._starting = self.ask(
            "start_grab", options, then=self._started, fail=self._failed_to_start
        )

    def _started(self, job_id: int) -> None:
        self.job_id = job_id
        early, self._early = self._early, []
        for event in early:
            self._on_event(event)
        if self._stop_wanted and self.running:
            self.ask("stop_grab", job_id)

    def _failed_to_start(self, err: BaseException) -> None:
        self._set_running(False)
        self._say(tr("grab.robots"))
        self.show_error(readable(err))

    def stop_grab(self) -> None:
        self.stop.setEnabled(False)
        self._stop_wanted = True
        if self.job_id is not None:
            self.ask("stop_grab", self.job_id)

    def _set_running(self, on: bool) -> None:
        self.running = on
        self.form_panel.setEnabled(not on)
        self.go.setEnabled(not on)
        self.stop.setEnabled(on)
        self.bar.setVisible(on)

    def _say(self, text: str, role: str = "muted") -> None:
        self.progress.setText(text)
        set_role(self.progress, role)

    def _on_event(self, event) -> None:
        if not self.running or not isinstance(
            event, ev.GrabFound | ev.GrabProgress | ev.GrabFinished
        ):
            return
        if self.job_id is None:
            self._early.append(event)
            return
        if event.job_id != self.job_id:
            return
        match event:
            case ev.GrabFound():
                self._found.append(make_link(event.url, "", event.file_name, event.size))
                if not self._timer.isActive():
                    self._timer.start()
            case ev.GrabProgress():
                self._say(
                    tr(
                        "grab.progress",
                        done=event.pages_done,
                        waiting=event.pages_waiting,
                        found=event.found,
                    )
                )
            case ev.GrabFinished():
                self._show_found()
                self._set_running(False)
                found = len(self.links.model.links)
                key = "grab.stopped" if event.stopped else "grab.finished"
                self._say(tr(key, found=found))
                if event.error_text:
                    self.show_error(tr_error(event.error_text))

    def _show_found(self) -> None:
        self._timer.stop()
        found, self._found = self._found, []
        if found:
            self.links.model.add_links(found)

    def done(self, result: int) -> None:
        if self.running:
            self.running = False
            if self.job_id is not None:
                self.bridge.call("stop_grab", self.job_id)
            else:  # it is just starting, so stop it as soon as its number is known
                self._starting.add_done_callback(partial(_stop_later, self.bridge))
        super().done(result)
