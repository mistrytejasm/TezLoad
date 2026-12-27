"""The icon next to the clock, and notifications."""

from collections.abc import Callable

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from tezload.branding import APP_NAME
from tezload.core.models import Status
from tezload.ui import art, formatting
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr
from tezload.ui.main_window import MainWindow
from tezload.ui.model import is_private, shown_name, status_text
from tezload.ui.widgets import Bindings


class Tray(QObject):
    def __init__(self, control: Controller, window: MainWindow):
        super().__init__(window)
        self.control, self.window = control, window
        self.icon = QSystemTrayIcon(art.app_icon(), self)
        self.live = Bindings(self)
        self.menu = QMenu()
        show = self.menu.addAction("", window.show_up)
        self.live.text(show.setText, "tray.show")
        self.menu.setDefaultAction(show)
        self.menu.addAction(window.action("add"))
        self.menu.addSeparator()
        self.menu.addAction(window.action("resume_all"))
        self.menu.addAction(window.action("pause_all"))
        self.menu.addSeparator()
        self.menu.addAction(window.action("settings"))
        self.menu.addAction(window.action("exit"))
        self.icon.setContextMenu(self.menu)
        self.icon.activated.connect(self._activated)
        self.icon.messageClicked.connect(self._clicked)
        self._click: Callable[[], None] = window.show_up
        self._told_hidden = False
        self._ended: list = []
        # Many downloads that end together give one message, not twenty.
        self._timer = QTimer(self, singleShot=True, interval=1200, timeout=self._tell_ended)
        control.status_changed.connect(self._status_changed)
        control.model.refreshed.connect(self._show_tip)
        window.hidden_to_tray.connect(self._hidden)
        self._show_tip()

    def start(self) -> bool:
        if not QSystemTrayIcon.isSystemTrayAvailable():
            return False
        self.icon.show()
        self.window.can_hide = True
        return True

    def retranslate(self) -> None:
        self.live.refresh_texts()
        self._show_tip()

    def say(self, title: str, text: str, click: Callable[[], None] | None = None) -> None:
        if self.control.settings.notifications:
            self._click = click or self.window.show_up
            self.icon.showMessage(title, text, art.app_icon(), 6000)

    def _activated(self, reason) -> None:
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.window.show_up()

    def _clicked(self) -> None:
        self._click()

    def _show_tip(self, *_args) -> None:
        active = self.control.active_count()
        speed = formatting.speed(self.control.model.total_speed())
        text = tr("tray.tip", count=active, speed=speed) if active else ""
        tip = f"{APP_NAME}\n{text}" if text else APP_NAME
        if tip != self.icon.toolTip():
            self.icon.setToolTip(tip)

    def _hidden(self) -> None:
        if not self._told_hidden:
            self._told_hidden = True
            self.say(APP_NAME, tr("tray.still_running"))

    def _status_changed(self, row, old: Status | None) -> None:
        if row.item.status in (Status.COMPLETED, Status.FAILED) and row.item.status != old:
            self._ended.append(row)
            self._timer.start()

    def _tell_ended(self) -> None:
        ended, self._ended = self._ended, []
        good = [row for row in ended if row.item.status is Status.COMPLETED]
        bad = [row for row in ended if row.item.status is Status.FAILED]
        if len(ended) == 1:
            row = ended[0]
            title = tr("tray.finished") if good else tr("tray.failed")
            # Windows keeps a history of notifications, so a private name must not go there.
            name = tr("tray.private") if is_private(row.item) else shown_name(row.item)
            text = name if good else f"{name}\n{status_text(row)}"

            def show() -> None:
                self.window.show_up()
                self.window.table.select_id(row.item.id)

            self.say(title, text, show)
        elif good or bad:
            parts = []
            if good:
                parts.append(tr("tray.finished_count", count=len(good)))
            if bad:
                parts.append(tr("tray.failed_count", count=len(bad)))
            self.say(APP_NAME, "\n".join(parts))

    def offer_link(self, name: str, url: str) -> None:
        self.say(tr("clipboard.title"), name, lambda: self.window.open_add(url))
