"""All settings, saved logins and the video tools."""

import re
from dataclasses import replace
from urllib.parse import urlsplit

from PySide6.QtCore import QSize
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QGridLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QScrollArea,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from tezload import config
from tezload.core.events import ToolProgress
from tezload.core.models import Credentials, ToolStatus
from tezload.ipc.protocol import ProtocolError, check_url
from tezload.ui import formatting
from tezload.ui.add_dialog import MAX_CONNECTIONS
from tezload.ui.bridge import readable
from tezload.ui.browser_setup import BrowserSetup
from tezload.ui.controller import Controller
from tezload.ui.i18n import LANGUAGES, tr, tr_error
from tezload.ui.patterns import is_full_folder, site_of, with_scheme
from tezload.ui.questions import limit_box, limit_value
from tezload.ui.widgets import (
    Dialog,
    FolderEdit,
    add_field,
    button,
    combo,
    confirm,
    form,
    label,
    named,
    row,
    set_role,
    themed_icon,
)

PAGES = {
    "general": "settings",
    "downloads": "download",
    "browser": "browser",
    "network": "globe",
    "logins": "tag",
    "tools": "video",
}
THEMES = ("system", "light", "dark")


def theme_box(current: str):
    return combo([(tr(f"theme.{name}"), name) for name in THEMES], current)


def language_box(current: str):
    return combo([(name, code) for code, name in LANGUAGES.items()], current)


def proxy_problem(address: str) -> str:
    """Only what the engine can use: http, https, socks5 and socks5h."""
    try:
        parts = urlsplit(address)
        fits = (
            parts.scheme in ("http", "https", "socks5", "socks5h")
            and bool(parts.hostname)
            and parts.port != 0
            and not re.search(r"\s", address)
        )
    except ValueError:
        fits = False
    if not fits:
        return tr("settings.bad_proxy")
    return tr("settings.proxy_login_apart") if "@" in parts.netloc else ""


class SettingsDialog(Dialog):
    def __init__(self, control: Controller, page: str = "general", parent: QWidget | None = None):
        super().__init__(control.bridge, tr("settings.title"), parent)
        self.control = control
        self.resize(860, 600)
        now = control.settings
        self.list = QListWidget()
        self.list.setObjectName("pages")
        named(self.list, tr("settings.title"))
        self.list.setFixedWidth(200)
        self.pages = QStackedWidget()
        for name, icon in PAGES.items():
            line = QListWidgetItem(themed_icon(icon, "muted"), tr(f"settings.{name}"))
            line.setSizeHint(QSize(0, 40))
            self.list.addItem(line)
            scroll = QScrollArea(widgetResizable=True)
            inside = QWidget()
            layout = QVBoxLayout(inside)
            layout.setContentsMargins(12, 0, 12, 0)
            layout.setSpacing(12)
            layout.addWidget(label(tr(f"settings.{name}"), "title"))
            getattr(self, f"_{name}")(layout, now)
            layout.addStretch(1)
            scroll.setWidget(inside)
            self.pages.addWidget(scroll)
        self.list.currentRowChanged.connect(self._show_page)
        self.body.addLayout(row(self.list, self.pages, stretch=1), 1)
        self.save = button(tr("button.save"), self.submit, "primary")
        self.save.setDefault(True)
        self.footer(None, button(tr("button.cancel"), self.reject), self.save)
        control.asked.connect(self._on_event)
        self._tools_asked = False
        self.show_page(page)

    def show_page(self, name: str) -> None:
        self.list.setCurrentRow(list(PAGES).index(name))

    def _show_page(self, place: int) -> None:
        self.pages.setCurrentIndex(place)
        if list(PAGES)[place] == "tools" and not self._tools_asked:
            self._tools_asked = True
            self._ask_tools(False)

    # ---- pages ----

    def _general(self, layout: QVBoxLayout, now) -> None:
        fields = form()
        self.language = add_field(fields, tr("settings.language"), language_box(now.language))
        self.theme = add_field(fields, tr("settings.theme"), theme_box(now.theme))
        layout.addLayout(fields)
        self.start_with_windows = self._check(
            layout, "settings.start_with_windows", now.start_with_windows
        )
        self.close_to_tray = self._check(layout, "settings.close_to_tray", now.close_to_tray)
        self.notifications = self._check(layout, "settings.notifications", now.notifications)
        self.watch_clipboard = self._check(
            layout, "settings.watch_clipboard", now.watch_clipboard, "settings.watch_clipboard_help"
        )

    def _downloads(self, layout: QVBoxLayout, now) -> None:
        fields = form()
        self.folder = FolderEdit(now.download_dir)
        add_field(fields, tr("settings.folder"), self.folder, self.folder.edit)
        self.connections = QSpinBox(minimum=1, maximum=MAX_CONNECTIONS)
        self.connections.setValue(now.max_connections)
        add_field(fields, tr("settings.connections"), self.connections)
        self.limit = add_field(fields, tr("settings.limit"), limit_box(now.speed_limit))
        layout.addLayout(fields)
        layout.addWidget(label(tr("settings.connections_help"), "muted"))
        self.show_progress = self._check(layout, "settings.show_progress", now.show_progress)
        # Microsoft Defender is a part of Windows. Elsewhere the box exists, but is not shown.
        place = layout if config.WINDOWS else QVBoxLayout()
        self.scan = self._check(
            place, "settings.scan", now.scan_after_download, "settings.scan_help"
        )

    def _browser(self, layout: QVBoxLayout, now) -> None:
        self.capture = self._check(layout, "settings.capture", now.capture_enabled)
        self.confirm_browser = self._check(
            layout, "settings.confirm_browser", now.confirm_browser_downloads
        )
        layout.addWidget(label(tr("browser.title"), "heading"))
        self.setup = BrowserSetup(self.control)
        layout.addWidget(self.setup)

    def _network(self, layout: QVBoxLayout, now) -> None:
        fields = form()
        self.proxy_kind = combo(
            [(tr("settings.proxy_system"), False), (tr("settings.proxy_own"), True)],
            now.proxy is not None,
        )
        add_field(fields, tr("settings.proxy"), self.proxy_kind)
        self.proxy = QLineEdit(now.proxy or "", placeholderText="http://proxy.example:8080")
        add_field(fields, tr("settings.proxy_address"), self.proxy)
        self.proxy_user = QLineEdit()
        add_field(fields, tr("login.user"), self.proxy_user)
        self.proxy_password = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        add_field(fields, tr("login.password"), self.proxy_password)
        layout.addLayout(fields)
        layout.addWidget(label(tr("settings.proxy_help"), "muted"))
        self.proxy_kind.currentIndexChanged.connect(self._enable_proxy)
        self._enable_proxy()

    def _enable_proxy(self) -> None:
        for widget in (self.proxy, self.proxy_user, self.proxy_password):
            widget.setEnabled(self.proxy_kind.currentData())

    def _logins(self, layout: QVBoxLayout, _now) -> None:
        layout.addWidget(label(tr("settings.logins_help"), "muted"))
        fields = form()
        self.site = QLineEdit(placeholderText="https://example.com")
        add_field(fields, tr("login.site"), self.site)
        self.site_user = QLineEdit()
        add_field(fields, tr("login.user"), self.site_user)
        self.site_password = QLineEdit(echoMode=QLineEdit.EchoMode.Password)
        add_field(fields, tr("login.password"), self.site_password)
        layout.addLayout(fields)
        self.login_save = button(tr("login.save"), self.save_login)
        self.login_delete = button(tr("login.delete"), self.delete_login, icon="trash")
        layout.addLayout(row(self.login_save, self.login_delete, None))
        self.login_message = label()
        layout.addWidget(self.login_message)

    def _tools(self, layout: QVBoxLayout, _now) -> None:
        layout.addWidget(label(tr("tools.help"), "muted"))
        self.tool_box = QFrame()
        self.tool_box.setObjectName("card")
        self.tool_grid = QGridLayout(self.tool_box)
        self.tool_grid.setContentsMargins(14, 12, 14, 12)
        self.tool_grid.setHorizontalSpacing(14)
        self.tool_grid.setVerticalSpacing(10)
        self.tool_grid.setColumnStretch(1, 1)
        self.tool_rows: dict[str, dict[str, QWidget]] = {}
        layout.addWidget(self.tool_box)
        self.tool_check = button(tr("tools.check"), lambda: self._ask_tools(True), icon="restart")
        self.tool_message = label(tr("tools.loading"), "muted")
        layout.addLayout(row(self.tool_check, self.tool_message, stretch=1))

    def _check(self, layout, key: str, on: bool, help_key: str = "") -> QCheckBox:
        box = QCheckBox(tr(key))
        box.setChecked(on)
        if help_key:
            box.setAccessibleDescription(tr(help_key))
            text = label(tr(help_key), "muted")
            text.setContentsMargins(26, 0, 0, 0)
            inside = QVBoxLayout()
            inside.setSpacing(2)
            inside.addWidget(box)
            inside.addWidget(text)
            layout.addLayout(inside)
        else:
            layout.addWidget(box)
        return box

    # ---- logins: saved at once, not with the Save button ----

    def _site(self) -> str | None:
        url = with_scheme(self.site.text())
        try:
            return site_of(check_url(url))
        except ProtocolError as err:
            self._login_said(tr_error(err.message), "error")
            return None

    def _login_said(self, text: str, role: str = "good") -> None:
        self.login_message.setText(text)
        set_role(self.login_message, role)

    def save_login(self) -> None:
        site, user = self._site(), self.site_user.text().strip()
        if not site:
            return
        if not user:
            self._login_said(tr("login.no_user"), "error")
            return
        self.ask(
            "save_login",
            site,
            Credentials(user, self.site_password.text()),
            then=lambda _: self._login_done(tr("login.saved", site=site)),
            fail=lambda err: self._login_said(readable(err), "error"),
        )

    def delete_login(self) -> None:
        if site := self._site():
            confirm(
                self,
                tr("login.delete"),
                tr("login.delete_question", site=site),
                tr("button.delete"),
                lambda: self.ask(
                    "save_login",
                    site,
                    None,
                    then=lambda _: self._login_done(tr("login.deleted", site=site)),
                    fail=lambda err: self._login_said(readable(err), "error"),
                ),
            )

    def _login_done(self, text: str) -> None:
        self.site_password.clear()
        self._login_said(text)

    # ---- video tools: also at once ----

    def _ask_tools(self, check: bool) -> None:
        self.tool_check.setEnabled(False)
        self.tool_message.setText(tr("tools.checking") if check else tr("tools.loading"))
        self.ask("tool_status", check, then=self._show_tools, fail=self._tools_failed)

    def _tools_failed(self, err: BaseException) -> None:
        self.tool_check.setEnabled(True)
        self.tool_message.setText(readable(err))
        for name in self.tool_rows:
            self._tool_busy(name, False)

    def _show_tools(self, found: list[ToolStatus]) -> None:
        self.tool_check.setEnabled(True)
        self.tool_message.setText("")
        for status in found:
            self._show_tool(status)

    def _show_tool(self, status: ToolStatus) -> None:
        name = status.name
        if name not in self.tool_rows:
            place = len(self.tool_rows)
            widgets = {
                "name": label(name, "heading", wrap=False),
                "text": label(),
                "bar": QProgressBar(textVisible=False),
                "update": button(tr("tools.update"), lambda: self._change_tool(name, True)),
                "back": button(tr("tools.roll_back"), lambda: self._change_tool(name, False)),
            }
            named(widgets["update"], f"{tr('tools.update')}: {name}")
            named(widgets["back"], f"{tr('tools.roll_back')}: {name}", tr("tools.roll_back_tip"))
            named(widgets["bar"], name)
            self.tool_rows[name] = widgets
            self.tool_grid.addWidget(widgets["name"], place * 2, 0)
            self.tool_grid.addWidget(widgets["text"], place * 2, 1)
            self.tool_grid.addWidget(widgets["update"], place * 2, 2)
            self.tool_grid.addWidget(widgets["back"], place * 2, 3)
            self.tool_grid.addWidget(widgets["bar"], place * 2 + 1, 1, 1, 3)
        widgets = self.tool_rows[name]
        if status.installed is None:
            text = tr("tools.missing")
        elif status.latest is None:
            text = tr("tools.installed", version=status.installed)
        elif status.latest == status.installed:
            text = tr("tools.newest", version=status.installed)
        else:
            text = tr("tools.newer", version=status.installed, latest=status.latest)
        widgets["text"].setText(text)
        widgets["can_update"] = status.installed is None or (
            status.latest is not None and status.latest != status.installed
        )
        widgets["can_go_back"] = status.can_roll_back
        self._tool_busy(name, False)

    def _tool_busy(self, name: str, busy: bool) -> None:
        widgets = self.tool_rows[name]
        widgets["bar"].setRange(0, 0)
        widgets["bar"].setVisible(busy)
        widgets["update"].setEnabled(not busy and widgets["can_update"])
        widgets["back"].setEnabled(not busy and widgets["can_go_back"])

    def _change_tool(self, name: str, update: bool) -> None:
        self._tool_busy(name, True)
        self.tool_message.setText("")
        self.ask(
            "update_tool" if update else "roll_back_tool",
            name,
            then=self._show_tool,
            fail=self._tools_failed,
        )

    def _on_event(self, event) -> None:
        if isinstance(event, ToolProgress) and event.name in self.tool_rows:
            widgets = self.tool_rows[event.name]
            bar = widgets["bar"]
            if event.total_bytes:
                bar.setRange(0, 1000)
                bar.setValue(int(event.done_bytes * 1000 / event.total_bytes))
            done = formatting.size(event.done_bytes)
            total = formatting.size(event.total_bytes)
            widgets["text"].setText(tr("details.size_of", done=done, total=total))

    # ---- saving ----

    def submit(self) -> None:
        proxy = self.proxy.text().strip() if self.proxy_kind.currentData() else None
        if proxy is not None and (problem := proxy_problem(proxy)):
            self.show_page("network")
            self.show_error(problem)
            self.proxy.setFocus()
            return
        if not is_full_folder(self.folder.path()):
            self.show_page("downloads")
            self.show_error(tr("add.bad_folder"))
            return
        new = replace(
            self.control.settings,
            download_dir=self.folder.path(),
            theme=self.theme.currentData(),
            language=self.language.currentData(),
            max_connections=self.connections.value(),
            speed_limit=limit_value(self.limit),
            proxy=proxy,
            start_with_windows=self.start_with_windows.isChecked(),
            close_to_tray=self.close_to_tray.isChecked(),
            notifications=self.notifications.isChecked(),
            watch_clipboard=self.watch_clipboard.isChecked(),
            scan_after_download=self.scan.isChecked(),
            capture_enabled=self.capture.isChecked(),
            show_progress=self.show_progress.isChecked(),
            confirm_browser_downloads=self.confirm_browser.isChecked(),
        )
        self.clear_error()
        self.save.setEnabled(False)
        user = self.proxy_user.text().strip()
        if proxy and user:
            login = Credentials(user, self.proxy_password.text())
            self.ask(
                "save_login", proxy, login, then=lambda _: self._store(new), fail=self._save_failed
            )
        else:
            self._store(new)

    def _store(self, new) -> None:
        self.control.save_settings(new, then=self.accept, fail=self._save_failed, owner=self)

    def _save_failed(self, err: BaseException) -> None:
        self.save.setEnabled(True)
        self.show_error(readable(err))
