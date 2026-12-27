"""Steps for adding the browser extension, with a live "Connected" line."""

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from tezload import config
from tezload.core.events import BrowserConnected
from tezload.ui import system
from tezload.ui.bridge import readable
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr
from tezload.ui.widgets import (
    Dialog,
    button,
    combo,
    label,
    named,
    row,
    set_role,
)

BROWSERS = {
    "Chrome": "chrome://extensions",
    "Brave": "brave://extensions",
    "Edge": "edge://extensions",
}


class BrowserSetup(QWidget):
    def __init__(self, control: Controller):
        super().__init__()
        self.control = control
        folder = str(config.extension_dir())
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)

        self.browser = combo([(name, name) for name in BROWSERS])
        named(self.browser, tr("browser.which"))
        self.browser.currentIndexChanged.connect(self._show_address)
        caption = label(tr("browser.which"), wrap=False)
        caption.setBuddy(self.browser)
        layout.addLayout(row(caption, self.browser, None))

        self.address = QLineEdit(readOnly=True)
        named(self.address, tr("browser.address"))
        copy_address = button(
            tr("button.copy"), lambda: control.copy(self.address.text()), icon="copy"
        )
        named(copy_address, f"{tr('button.copy')}: {tr('browser.address')}")
        layout.addWidget(label(tr("browser.step1")))
        layout.addLayout(row(self.address, copy_address, stretch=0))
        layout.addWidget(label(tr("browser.step2")))
        layout.addWidget(label(tr("browser.step3")))
        self.folder = QLineEdit(folder, readOnly=True)
        named(self.folder, tr("browser.folder"))
        copy_folder = button(tr("button.copy"), lambda: control.copy(folder), icon="copy")
        named(copy_folder, f"{tr('button.copy')}: {tr('browser.folder')}")
        self.open = button(tr("browser.open_folder"), self._open, icon="folder")
        layout.addLayout(row(self.folder, copy_folder, self.open, stretch=0))
        layout.addWidget(label(tr("browser.step4")))

        self.state = label("", "heading")
        layout.addSpacing(4)
        layout.addWidget(self.state)
        self.message = label("", "muted")
        self.repair = button(tr("browser.repair"), self.repair_connection, icon="restart")
        named(self.repair, tr("browser.repair"), tr("browser.repair_tip"))
        layout.addLayout(row(self.repair, self.message, stretch=1))

        control.asked.connect(self._on_event)
        self._timer = QTimer(self, interval=3000, timeout=self._ask)
        self._show_address()
        self._show_state()

    def showEvent(self, event) -> None:
        super().showEvent(event)
        self._ask()
        self._timer.start()

    def hideEvent(self, event) -> None:
        self._timer.stop()
        super().hideEvent(event)

    def _show_address(self) -> None:
        self.address.setText(BROWSERS[self.browser.currentData()])

    def _ask(self) -> None:
        self.control.bridge.call("browser_state", then=self._got, fail=lambda _: None, owner=self)

    def _got(self, browsers: dict[str, str]) -> None:
        self.control.browsers.update(browsers)
        self._show_state()

    def _on_event(self, event) -> None:
        if isinstance(event, BrowserConnected):
            self._show_state()

    def _show_state(self) -> None:
        if browsers := self.control.browsers:
            names = ", ".join(sorted(name.capitalize() for name in browsers))
            self.state.setText(tr("browser.connected", names=names))
            set_role(self.state, "good")
        else:
            self.state.setText(tr("browser.waiting"))
            set_role(self.state, "heading")

    def _open(self) -> None:
        self.control.bridge.run(
            system.open_path,
            self.folder.text(),
            fail=lambda err: self.message.setText(readable(err)),
            owner=self,
        )

    def repair_connection(self) -> None:
        self.repair.setEnabled(False)
        self.control.bridge.call(
            "register_browsers", then=self._repaired, fail=self._repair_failed, owner=self
        )

    def _repaired(self, names: list[str]) -> None:
        self.repair.setEnabled(True)
        self.message.setText(tr("browser.repaired", names=", ".join(names)))

    def _repair_failed(self, err: BaseException) -> None:
        self.repair.setEnabled(True)
        self.message.setText(readable(err))


class BrowserDialog(Dialog):
    def __init__(self, control: Controller, parent: QWidget | None = None):
        super().__init__(control.bridge, tr("browser.title"), parent)
        self.setMinimumWidth(640)
        self.setup = BrowserSetup(control)
        self.body.addWidget(self.setup)
        self.body.addStretch(1)
        close = button(tr("button.close"), self.accept, "primary")
        close.setDefault(True)
        self.footer(None, close)
