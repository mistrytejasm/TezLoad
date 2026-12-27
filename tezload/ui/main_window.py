"""The main window: sidebar, download list, details and all actions."""

from collections import deque
from collections.abc import Callable
from dataclasses import replace

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QAction, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLineEdit,
    QMainWindow,
    QMenu,
    QSplitter,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from tezload.branding import APP_NAME
from tezload.core import events as ev
from tezload.core.models import Category, Download, Status
from tezload.ui import art, formatting, system
from tezload.ui.about import AboutDialog, ShortcutsDialog
from tezload.ui.add_dialog import AddDialog
from tezload.ui.batch_dialog import BatchDialog, ChooseLinksDialog
from tezload.ui.bridge import readable
from tezload.ui.browser_setup import BrowserDialog
from tezload.ui.categories_dialog import CategoriesDialog
from tezload.ui.controller import Controller, can_pause, can_resume, full_path, needs_link
from tezload.ui.details import DetailsPanel
from tezload.ui.grabber_dialog import GrabberDialog
from tezload.ui.i18n import tr, tr_error
from tezload.ui.model import GROUPS, Column, Filter, is_private, shown_name
from tezload.ui.patterns import clipboard_link, name_of
from tezload.ui.progress_window import ProgressWindow, side_by_side
from tezload.ui.questions import (
    RefreshLinkDialog,
    SpeedLimitDialog,
    ask_file_changed,
    ask_remove,
)
from tezload.ui.queues_dialog import FinishDialog, QueuesDialog
from tezload.ui.settings_dialog import SettingsDialog
from tezload.ui.sidebar import Sidebar, category_icon, queue_name
from tezload.ui.table import DownloadTable
from tezload.ui.video_dialog import VideoDialog
from tezload.ui.widgets import (
    Bindings,
    Dialog,
    Notice,
    button,
    confirm,
    label,
    menu_text,
    pick_open_file,
    pick_save_file,
    themed_icon,
)
from tezload.ui.wizard import Wizard

DATES = ("any", "today", "week", "month", "older")

# name: (icon, shortcut). The text is the translation "action.<name>".
ACTIONS = {
    "add": ("add", "Ctrl+N"),
    "video": ("video", "Ctrl+Shift+V"),
    "batch": ("batch", "Ctrl+B"),
    "grabber": ("globe", "Ctrl+G"),
    "import": ("document", ""),
    "export": ("document", ""),
    "exit": ("close", "Ctrl+Q"),
    "open": ("open", "Ctrl+O"),
    "open_folder": ("folder", "Ctrl+Shift+O"),
    "resume": ("play", "Ctrl+R"),
    "pause": ("pause", "Ctrl+P"),
    "restart": ("restart", "Ctrl+Shift+R"),
    "remove": ("trash", "Del"),
    "remove_all": ("trash", "Ctrl+Shift+Del"),
    "progress": ("speed", "Ctrl+I"),
    "resume_all": ("play_all", "Ctrl+Alt+R"),
    "pause_all": ("pause_all", "Ctrl+Alt+P"),
    "copy_link": ("copy", "Ctrl+Shift+C"),
    "new_link": ("link", "Ctrl+L"),
    "move_up": ("up", "Alt+Up"),
    "move_down": ("down", "Alt+Down"),
    "limit": ("speed", ""),
    "limit_all": ("speed", "Ctrl+Shift+L"),
    "properties": ("document", "Alt+Return"),
    "find": ("search", "Ctrl+F"),
    "queue_start": ("play", ""),
    "queue_stop": ("pause", ""),
    "queues": ("queue", "Ctrl+U"),
    "categories": ("tag", ""),
    "settings": ("settings", "Ctrl+,"),
    "browser": ("browser", ""),
    "shortcuts": ("info", "F1"),
    "wizard": ("restart", ""),
    "about": ("info", ""),
}


class MainWindow(QMainWindow):
    exit_wanted = Signal()
    hidden_to_tray = Signal()

    def __init__(self, control: Controller):
        super().__init__()
        self.control = control
        self.model = control.model
        self.can_hide = False  # set when there is a tray icon
        self.exiting = False
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(art.app_icon())
        self.resize(1180, 740)
        self.setMinimumSize(760, 500)
        self.live = Bindings(self)
        self.dialogs: dict[str, Dialog] = {}  # one of each kind, so none opens twice
        self._waiting: deque[tuple[int | None, Callable[[], Dialog]]] = deque()
        self._network: float | None = None
        self.progress: dict[int, ProgressWindow] = {}
        self._soon: int | None = None  # its window opens when the list knows it
        self._question: tuple[int | None, Dialog] | None = None
        self._finish: FinishDialog | None = None
        self._offered = ""

        self.actions_by_name: dict[str, QAction] = {}
        for name, (icon, keys) in ACTIONS.items():
            action = QAction(self)
            action.triggered.connect(getattr(self, f"do_{name}"))
            if keys:
                action.setShortcut(QKeySequence(keys))
            self.live.text(action.setText, f"action.{name}")
            role = "on_accent" if name == "add" else "text"
            self.live.icon(action.setIcon, icon, role)
            self.actions_by_name[name] = action
            self.addAction(action)
        self._build()
        self._build_menus()
        self._connect()
        self._show_filter()
        self._update_actions()

    def action(self, name: str) -> QAction:
        return self.actions_by_name[name]

    # ---- building ----

    def _build(self) -> None:
        bar = QToolBar()
        bar.setMovable(False)
        bar.setFloatable(False)
        bar.setIconSize(QSize(20, 20))
        bar.setContextMenuPolicy(Qt.ContextMenuPolicy.PreventContextMenu)
        self.live.text(bar.setWindowTitle, "toolbar.title")
        beside = Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        for name in (
            "add video | resume pause restart remove | resume_all pause_all | "
            "batch grabber queues settings"
        ).split():
            if name == "|":
                bar.addSeparator()
                continue
            bar.addAction(self.action(name))
            widget = bar.widgetForAction(self.action(name))
            widget.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            self.live.text(widget.setAccessibleName, f"action.{name}")
            if name == "add":
                widget.setObjectName("primary")
            if name in ("add", "video", "resume", "pause", "remove"):
                widget.setToolButtonStyle(beside)
        self.toolbar = bar
        self.addToolBar(bar)

        self.sidebar = Sidebar()
        self.sidebar.setMinimumWidth(170)
        self.live.text(self.sidebar.setAccessibleName, "sidebar.title")

        self.search = QLineEdit(clearButtonEnabled=True)
        self.live.text(self.search.setPlaceholderText, "filter.search")
        self.live.text(self.search.setAccessibleName, "filter.search")
        self.search_icon = self.search.addAction(
            themed_icon("search", "muted"), QLineEdit.ActionPosition.LeadingPosition
        )
        self.live.icon(self.search_icon.setIcon, "search", "muted")
        self.status_filter = QComboBox()
        self.date_filter = QComboBox()
        for box, names, prefix in (
            (self.status_filter, GROUPS, "group"),
            (self.date_filter, DATES, "date"),
        ):
            for place, name in enumerate(names):
                box.addItem("", name)
                self.live.text(
                    lambda text, box=box, place=place: box.setItemText(place, text),
                    f"{prefix}.{name}",
                )
            box.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.live.text(self.status_filter.setAccessibleName, "column.status")
        self.live.text(self.date_filter.setAccessibleName, "column.added")
        self.queue_start = button("", self.action("queue_start").trigger)
        self.queue_stop = button("", self.action("queue_stop").trigger)
        for widget, name, icon in (
            (self.queue_start, "queue_start", "play"),
            (self.queue_stop, "queue_stop", "pause"),
        ):
            self.live.text(widget.setText, f"action.{name}")
            self.live.icon(widget.setIcon, icon)

        filters = QHBoxLayout()
        filters.setSpacing(8)
        filters.addWidget(self.search, 1)
        for widget in (self.queue_start, self.queue_stop, self.status_filter, self.date_filter):
            filters.addWidget(widget)

        self.table = DownloadTable(self.model)
        self.live.text(self.table.setAccessibleName, "list.title")
        self.details = DetailsPanel()
        self.details.setMinimumHeight(236)
        self.split = QSplitter(Qt.Orientation.Vertical)
        self.split.setChildrenCollapsible(False)
        self.split.setHandleWidth(8)
        self.split.addWidget(self.table)
        self.split.addWidget(self.details)
        self.split.setStretchFactor(0, 1)
        self.split.setStretchFactor(1, 0)
        self.split.setSizes([400, 240])

        self.notice = Notice()
        right = QWidget()
        layout = QVBoxLayout(right)
        layout.setContentsMargins(12, 6, 12, 10)
        layout.setSpacing(8)
        layout.addWidget(self.notice)
        layout.addLayout(filters)
        layout.addWidget(self.split, 1)
        middle = QSplitter(Qt.Orientation.Horizontal)
        middle.setChildrenCollapsible(False)
        middle.setHandleWidth(1)
        middle.addWidget(self.sidebar)
        middle.addWidget(right)
        middle.setStretchFactor(0, 0)
        middle.setStretchFactor(1, 1)
        middle.setSizes([220, 960])
        self.setCentralWidget(middle)

        self.speed_text = label(wrap=False)
        self.network_text = label(wrap=False)  # empty until Windows gave the first number
        self.count_text = label(wrap=False)
        self.browser_text = label(wrap=False)
        self.limit_button = button("", self.do_limit_all, "flat")
        self.live.icon(self.limit_button.setIcon, "speed", "muted")
        status = self.statusBar()
        status.setSizeGripEnabled(False)
        status.addWidget(self.speed_text)
        status.addWidget(self.network_text)
        status.addWidget(self.count_text)
        status.addPermanentWidget(self.browser_text)
        status.addPermanentWidget(self.limit_button)

    def _menu(self, key: str, names: str) -> QMenu:
        menu = self.menuBar().addMenu("")
        self.live.text(menu.setTitle, key)
        for name in names.split():
            if name == "|":
                menu.addSeparator()
            else:
                menu.addAction(self.action(name))
        return menu

    def _build_menus(self) -> None:
        self._menu("menu.file", "add video batch grabber | import export | exit")
        self._menu(
            "menu.downloads",
            "open open_folder progress | resume pause restart new_link | resume_all pause_all | "
            "move_up move_down | copy_link limit properties | remove remove_all",
        )
        self._menu("menu.queues", "queue_start queue_stop | queues")
        self._menu("menu.tools", "find | categories limit_all | browser settings")
        self._menu("menu.help", "shortcuts wizard about")

    def _connect(self) -> None:
        control = self.control
        self.sidebar.chosen.connect(self._sidebar_chosen)
        self.sidebar.queue_menu.connect(self._queue_menu)
        self.sidebar.category_menu.connect(self._category_menu)
        self.sidebar.dropped.connect(lambda ids, queue_id: control.move(ids, queue_id, None))
        self.search.textChanged.connect(self._show_filter)
        self.status_filter.activated.connect(self._status_picked)
        self.date_filter.activated.connect(self._show_filter)
        self.table.selectionModel().selectionChanged.connect(self._selection_changed)
        self.table.selectionModel().currentChanged.connect(self._selection_changed)
        self.table.customContextMenuRequested.connect(self._table_menu)
        self.table.opened.connect(self._default_action)
        self.table.dropped.connect(self._dropped)
        self.table.installEventFilter(self)
        self.model.refreshed.connect(self._rows_changed)
        self.model.counted.connect(self._show_counts)
        self.model.modelReset.connect(self._selection_changed)
        self.details.new_link.connect(self.open_new_link)
        self.details.restart.connect(lambda item_id: self._restart_one(item_id))
        self.details.resume.connect(lambda item_id: control.resume([item_id]))
        control.lists_changed.connect(self._show_lists)
        control.queue_running.connect(self._show_running)
        control.settings_changed.connect(lambda *_: self._show_status())
        control.asked.connect(self.on_event)
        control.network_changed.connect(self._show_network)
        control.status_changed.connect(self._status_changed)
        control.video_wanted.connect(self.open_video)
        control.started.connect(self._started)
        control.bridge.failed.connect(self.show_error)
        self._show_lists()

    def retranslate(self) -> None:
        self.live.refresh_texts()
        self.details.retranslate()
        for shown in self.progress.values():
            shown.retranslate()
        if self._network is not None:
            self._show_network(self._network)
        self._show_lists()
        self.model.headerDataChanged.emit(Qt.Orientation.Horizontal, 0, len(Column) - 1)
        self.table.viewport().update()
        self._update_actions()

    def restyle(self) -> None:
        """The theme changed. Icons of actions update themselves, the others are made again."""
        self._show_lists()
        self.table.viewport().update()

    # ---- showing things ----

    def show_error(self, text: str) -> None:
        self.notice.say(text, "error")

    def show_up(self) -> None:
        if self.isMinimized():
            self.showNormal()
        else:
            self.show()
        self.raise_()
        self.activateWindow()

    def _show_lists(self) -> None:
        control = self.control
        self.sidebar.fill(control.categories, control.queues, control.running)
        self._show_counts()
        self._show_running()

    def _show_counts(self) -> None:
        self.sidebar.show_counts(self.model.counts())
        self._show_status()
        self._update_actions()

    def _show_running(self) -> None:
        self.sidebar.show_running(self.control.running)
        self._update_actions()

    def _show_network(self, speed: float) -> None:
        self._network = speed
        text = tr("status_bar.network", speed=formatting.network(speed))
        self.network_text.setText(text)
        self.network_text.setToolTip(tr("status_bar.network_tip"))
        self.details.show_network(speed)
        for shown in self.progress.values():
            shown.details.show_network(speed)

    def _show_status(self) -> None:
        speed = self.model.total_speed()
        rows = self.model.rows.values()
        waiting = sum(row.item.status is Status.QUEUED for row in rows)
        self.speed_text.setText(
            tr("status_bar.speed", speed=formatting.speed(speed) if speed else "0 KB/s")
        )
        self.count_text.setText(
            tr("status_bar.counts", active=self.control.active_count(), waiting=waiting)
        )
        limit = self.control.settings.speed_limit
        text = formatting.speed(limit) if limit else tr("limit.none")
        self.limit_button.setText(tr("status_bar.limit", limit=text))
        names = ", ".join(sorted(name.capitalize() for name in self.control.browsers))
        self.browser_text.setText(tr("browser.connected", names=names) if names else "")

    def _rows_changed(self, ids: set[int]) -> None:
        self._show_status()
        if self.details.item_id in ids:
            self.details.show_row(self.model.get(self.details.item_id))
        for item_id in ids.intersection(self.progress):
            self.progress[item_id].refresh()
        if self._soon in ids:
            self.show_progress(self._soon)
        if ids.intersection(self.table.selected_ids()):
            self._update_actions()

    # ---- filters ----

    def _sidebar_chosen(self, kind: str, value) -> None:
        if kind == "group":
            self.status_filter.setCurrentIndex(list(GROUPS).index(value))
        self._show_filter()

    def _status_picked(self) -> None:
        kind, _ = self.sidebar.current_key() or ("group", None)
        if kind == "group":
            self.sidebar.select(("group", self.status_filter.currentData()), quiet=True)
        self._show_filter()

    def _show_filter(self, *_args) -> None:
        kind, value = self.sidebar.current_key() or ("group", "all")
        in_queue = kind == "queue"
        self.model.filter = Filter(
            group=self.status_filter.currentData(),
            category_id=value if kind == "category" else None,
            queue_id=value if in_queue else None,
            added=self.date_filter.currentData(),
            text=self.search.text(),
        )
        # A queue is shown in its own order, which can be changed by dragging.
        was_queue = not self.table.isColumnHidden(Column.ORDER)
        self.table.setColumnHidden(Column.ORDER, not in_queue)
        self.table.setColumnHidden(Column.ADDED, in_queue)
        if in_queue and not was_queue:
            self.table.sortByColumn(Column.ORDER, Qt.SortOrder.AscendingOrder)
        elif not in_queue and was_queue:
            self.table.sortByColumn(Column.ADDED, Qt.SortOrder.DescendingOrder)
        else:
            self.model.set_filter(self.model.filter)
        self.queue_start.setVisible(in_queue)
        self.queue_stop.setVisible(in_queue)
        self._selection_changed()

    def _queue_id(self) -> int | None:
        return self.model.filter.queue_id

    # ---- selection ----

    def selected(self) -> list[Download]:
        rows = (self.model.get(item_id) for item_id in self.table.selected_ids())
        return [row.item for row in rows if row]

    def _selection_changed(self, *_args) -> None:
        ids = self.table.selected_ids()
        current = self.model.row_at(self.table.currentIndex().row())
        if len(ids) != 1 and (current is None or current.item.id not in ids):
            current = None
        elif len(ids) == 1:
            current = self.model.get(ids[0])
        self.details.show_row(current)
        self._update_actions()

    def _update_actions(self) -> None:
        items = self.selected()
        one = items[0] if len(items) == 1 else None
        done = bool(one) and one.status is Status.COMPLETED
        rows = self.model.rows.values()
        queue_id = self._queue_id()
        running = queue_id in self.control.running
        reorder = bool(items) and self.model.can_reorder
        for name, on in {
            "open": done,
            "open_folder": bool(one),
            "resume": any(can_resume(item.status) for item in items),
            "pause": any(can_pause(item.status) for item in items),
            "restart": bool(items),
            "remove": bool(items),
            "remove_all": bool(self.model.view),
            "progress": bool(one),
            "copy_link": bool(items),
            "new_link": bool(one) and not done,
            "limit": bool(items),
            "properties": bool(one) and not self._is_active(one),
            "move_up": reorder,
            "move_down": reorder,
            "queue_start": queue_id is not None and not running,
            "queue_stop": queue_id is not None and running,
            "pause_all": any(can_pause(row.item.status) for row in rows),
            "resume_all": any(row.item.status is Status.PAUSED for row in rows),
        }.items():
            self.action(name).setEnabled(on)
        self.queue_start.setEnabled(self.action("queue_start").isEnabled())
        self.queue_stop.setEnabled(self.action("queue_stop").isEnabled())

    def _is_active(self, item: Download) -> bool:
        row = self.model.get(item.id)
        return bool(row and row.active)

    def _default_action(self) -> None:
        """Enter or a double click: open a finished file, otherwise pause or resume."""
        items = self.selected()
        if len(items) == 1 and items[0].status is Status.COMPLETED:
            self.do_open()
        elif items:
            self._toggle()

    def _toggle(self) -> None:
        if any(self._is_active(item) for item in self.selected()):
            self.do_pause()
        else:
            self.do_resume()

    def eventFilter(self, watched, event) -> bool:
        if (
            watched is self.table
            and event.type() == event.Type.KeyPress
            and event.key() == Qt.Key.Key_Space
        ):
            self._toggle()
            return True
        return super().eventFilter(watched, event)

    def _dropped(self, ids: list[int], before: int | None) -> None:
        self.control.move(ids, self._queue_id(), before)

    # ---- context menus ----

    def _fill_menu(self, menu: QMenu, names: str) -> None:
        for name in names.split():
            if name == "|":
                menu.addSeparator()
            else:
                menu.addAction(self.action(name))

    def table_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        items = self.selected()
        if not items:
            self._fill_menu(menu, "add video batch | remove_all")
            return menu
        self._fill_menu(menu, "open open_folder progress | resume pause restart new_link |")
        ids = [item.id for item in items]
        queues = menu.addMenu(themed_icon("queue"), tr("menu.move_to_queue"))
        for queue in self.control.queues:
            action = queues.addAction(menu_text(queue_name(queue)))
            action.triggered.connect(
                lambda _=False, queue=queue: self.control.move(ids, queue.id, None)
            )
        kinds = menu.addMenu(themed_icon("tag"), tr("menu.set_category"))
        choices: list[Category | None] = [None, *self.control.categories]
        for category in choices:
            text = menu_text(category.name) if category else tr("category.none")
            icon = themed_icon(category_icon(category) if category else "file", "muted")
            category_id = category.id if category else None
            action = kinds.addAction(icon, text)
            action.triggered.connect(
                lambda _=False, category_id=category_id: self.control.set_category(ids, category_id)
            )
        kinds.setEnabled(any(not self._is_active(item) for item in items))
        self._fill_menu(menu, "| copy_link limit properties | remove remove_all")
        return menu

    def _table_menu(self, place) -> None:
        self.table_menu().popup(self.table.viewport().mapToGlobal(place))

    def _queue_menu(self, queue_id: int, place) -> None:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        running = queue_id in self.control.running
        call = self.control.bridge.call
        start = menu.addAction(themed_icon("play"), tr("action.queue_start"))
        start.triggered.connect(lambda: call("start_queue", queue_id))
        start.setEnabled(not running)
        stop = menu.addAction(themed_icon("pause"), tr("action.queue_stop"))
        stop.triggered.connect(lambda: call("stop_queue", queue_id))
        stop.setEnabled(running)
        menu.addSeparator()
        edit = menu.addAction(themed_icon("settings"), tr("menu.edit"))
        edit.triggered.connect(lambda: self.open_queues(queue_id))
        menu.popup(place)

    def _category_menu(self, category_id: int, place) -> None:
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        edit = menu.addAction(themed_icon("settings"), tr("menu.edit"))
        edit.triggered.connect(lambda: self.open_categories(category_id))
        menu.popup(place)

    # ---- dialogs ----

    def open(self, name: str, make: Callable[[], Dialog]) -> Dialog:
        """Show a dialog, or bring the open one to the front."""
        dialog = self.dialogs.get(name)
        if dialog is None:
            dialog = self.dialogs[name] = make()
            dialog.finished.connect(lambda _: self.dialogs.pop(name, None))
        dialog.present()
        return dialog

    def _home(self) -> QWidget | None:
        """A dialog must also appear when the main window is hidden in the tray."""
        return self if self.isVisible() and not self.isMinimized() else None

    def do_add(self) -> None:
        self.open_add("" if "add" in self.dialogs else self._copied_link())

    def open_add(self, url: str = "") -> None:
        name, old = "add", self.dialogs.get("add")
        if old and url and not old.url.text():
            old.url.setText(url)
            old.check()
        elif old and url and old.url.text() != url:
            name = f"add {url}"  # the open one is busy with another link
        self.open(name, lambda: AddDialog(self.control, url, self._home()))

    def _copied_link(self) -> str:
        """Paste for the user when the clipboard holds one link to a file."""
        text = QGuiApplication.clipboard().text()
        return clipboard_link(text, self.control.known_extensions()) or ""

    def do_video(self) -> None:
        self.open_video("")

    def open_video(self, url: str) -> None:
        old = self.dialogs.get("video")
        if old and url:
            old.cancel_look()  # it may still be looking at another link
            old.url.setText(url)
            old.look()
        self.open("video", lambda: VideoDialog(self.control, url, self._home()))

    def do_batch(self) -> None:
        self.open("batch", lambda: BatchDialog(self.control, parent=self._home()))

    def do_grabber(self) -> None:
        self.open("grabber", lambda: GrabberDialog(self.control, parent=self._home()))

    def do_queues(self) -> None:
        self.open_queues(self._queue_id())

    def open_queues(self, queue_id: int | None) -> None:
        self.open("queues", lambda: QueuesDialog(self.control, queue_id, self._home()))

    def do_categories(self) -> None:
        self.open_categories(self.model.filter.category_id)

    def open_categories(self, category_id: int | None) -> None:
        self.open("categories", lambda: CategoriesDialog(self.control, category_id, self._home()))

    def do_settings(self) -> None:
        self.open_settings()

    def open_settings(self, page: str = "general") -> None:
        dialog = self.open("settings", lambda: SettingsDialog(self.control, page, self._home()))
        dialog.show_page(page)

    def do_browser(self) -> None:
        self.open("browser", lambda: BrowserDialog(self.control, self._home()))

    def do_wizard(self) -> None:
        self.open("wizard", lambda: Wizard(self.control, self._home()))

    def do_about(self) -> None:
        self.open("about", lambda: AboutDialog(self._home()))

    def do_shortcuts(self) -> None:
        actions = list(self.actions_by_name.values())
        self.open("shortcuts", lambda: ShortcutsDialog(actions, self._home()))

    def do_find(self) -> None:
        self.search.setFocus()
        self.search.selectAll()

    # ---- actions on downloads ----

    def do_open(self) -> None:
        items = self.selected()
        if len(items) == 1 and items[0].status is Status.COMPLETED:
            self._open_file(items[0], self)

    def _open_file(self, item: Download, home) -> None:
        """`home` is the window that shows questions and errors."""
        row = self.model.get(item.id)
        if row and row.scan and row.scan[0] is False:
            self._ask_open(item, tr("open.threat"), home)
        else:
            self.control.open_file(item, fail=lambda err: self._not_opened(item, err, home))

    def _not_opened(self, item: Download, err: BaseException, home) -> None:
        if isinstance(err, system.NotSure):
            self._ask_open(item, tr("open.not_sure"), home)
        else:
            home.show_error(readable(err))

    def _ask_open(self, item: Download, text: str, home) -> None:
        confirm(
            home,
            tr("open.title"),
            text,
            tr("open.button"),
            lambda: self.control.open_file(item, sure=True),
            details=full_path(item),
        )

    def do_open_folder(self) -> None:
        if items := self.selected():
            self.control.open_folder(items[0])

    def do_resume(self) -> None:
        self._resume(self.selected())

    def _resume(self, items: list[Download]) -> None:
        items = self._not_asked([item for item in items if can_resume(item.status)])
        if len(items) == 1 and needs_link(items[0]):
            self.open_new_link(items[0].id)
            return
        self.control.resume([item.id for item in items if not needs_link(item)])

    def do_pause(self) -> None:
        self.control.pause([item.id for item in self.selected() if can_pause(item.status)])

    def _not_asked(self, items: list[Download]) -> list[Download]:
        """A download whose question is still open starts only with the answer."""
        asked = {item_id for item_id, _ in self._waiting}
        if self._question:
            asked.add(self._question[0])
        if any(item.id in asked for item in items):
            self._question[1].present()
        return [item for item in items if item.id not in asked]

    def do_restart(self) -> None:
        self._restart(self.selected())

    def _restart_one(self, item_id: int, home: QWidget | None = None) -> None:
        if row := self.model.get(item_id):
            self._restart([row.item], home)

    def _restart(self, items: list[Download], home: QWidget | None = None) -> None:
        """Asks first, because everything that was downloaded is thrown away."""
        items = self._not_asked(items)
        if not items:
            return
        ids = [item.id for item in items]
        if not any(item.done_bytes for item in items):
            self.control.restart(ids)
            return
        confirm(
            home or self,
            tr("restart.title"),
            tr("restart.text"),
            tr("restart.button"),
            lambda: self.control.restart(ids),
            details=shown_name(items[0]) if len(items) == 1 else "",
        )

    def do_remove(self) -> None:
        if items := self.selected():
            ask_remove(self.control, items, self)

    def do_remove_all(self) -> None:
        """Everything that the list shows now, so a filter also limits this."""
        if items := [self.model.get(item_id).item for item_id in self.model.view]:
            ask_remove(self.control, items, self, everything=True)

    # ---- a window for one download ----

    def do_progress(self) -> None:
        if items := self.selected():
            self.show_progress(items[0].id)

    def _started(self, item_id: int) -> None:
        if self.control.settings.show_progress:
            self.show_progress(item_id)

    def show_progress(self, item_id: int) -> None:
        if self.model.get(item_id) is None:
            self._soon = item_id  # the list hears about a new download a moment later
            return
        self._soon = None
        shown = self.progress.get(item_id)
        if shown is None:
            shown = ProgressWindow(self.control, item_id, self._network)
            side_by_side(shown, len(self.progress))
            self.progress[item_id] = shown
            shown.finished.connect(lambda _: self.progress.pop(item_id, None))
            shown.toggled.connect(self._toggle_one)
            shown.removed.connect(lambda item: ask_remove(self.control, [item], shown))
            shown.opened.connect(lambda item: self._open_file(item, shown))
            shown.details.new_link.connect(self.open_new_link)
            shown.details.restart.connect(lambda found: self._restart_one(found, shown))
            shown.details.resume.connect(lambda _: shown.row and self._resume([shown.row.item]))
        shown.present()

    def _toggle_one(self, item: Download) -> None:
        if self._is_active(item):
            self.control.pause([item.id])
        else:
            self._resume([item])

    def do_resume_all(self) -> None:
        self.control.bridge.call("resume_all")

    def do_pause_all(self) -> None:
        self.control.bridge.call("pause_all")

    def do_copy_link(self) -> None:
        self.control.copy("\n".join(item.url for item in self.selected()))

    def do_new_link(self) -> None:
        items = self.selected()
        if len(items) == 1:
            self.open_new_link(items[0].id)

    def open_new_link(self, item_id: int) -> None:
        if row := self.model.get(item_id):
            self.open(
                f"new_link{item_id}",
                lambda: RefreshLinkDialog(self.control, row.item, self._home()),
            )

    def do_move_up(self) -> None:
        self.control.step(self.table.selected_ids(), -1)

    def do_move_down(self) -> None:
        self.control.step(self.table.selected_ids(), 1)

    def do_limit(self) -> None:
        items = self.selected()
        if not items:
            return
        ids = [item.id for item in items]

        def set_limit(rate: int | None) -> None:
            for item_id in ids:
                self.control.bridge.call(
                    "set_speed_limit",
                    rate,
                    item_id,
                    then=lambda _, item_id=item_id: self._limit_set(item_id, rate),
                    owner=self,
                )

        title = tr("limit.title")
        first = items[0].speed_limit
        many = len(items) > 1
        details = tr("limit.many", count=len(items)) if many else shown_name(items[0])
        if old := self.dialogs.get("limit"):
            old.reject()  # it belongs to the downloads that were chosen before
        self.open("limit", lambda: SpeedLimitDialog(title, first, set_limit, self._home(), details))

    def _limit_set(self, item_id: int, rate: int | None) -> None:
        if row := self.model.get(item_id):
            row.item.speed_limit = rate

    def do_limit_all(self) -> None:
        def set_limit(rate: int | None) -> None:
            self.control.save_settings(replace(self.control.settings, speed_limit=rate))

        now = self.control.settings.speed_limit
        title = tr("limit.title_all")
        self.open("limit_all", lambda: SpeedLimitDialog(title, now, set_limit, self._home()))

    def do_properties(self) -> None:
        items = self.selected()
        if len(items) == 1 and not self._is_active(items[0]):
            item = items[0]
            self.open(
                f"edit{item.id}", lambda: AddDialog.for_edit(self.control, item, self._home())
            )

    def do_queue_start(self) -> None:
        if (queue_id := self._queue_id()) is not None:
            self.control.bridge.call("start_queue", queue_id)

    def do_queue_stop(self) -> None:
        if (queue_id := self._queue_id()) is not None:
            self.control.bridge.call("stop_queue", queue_id)

    def do_import(self) -> None:
        if path := pick_open_file(self, tr("action.import"), "JSON (*.json)"):
            self.control.bridge.call(
                "import_list",
                path,
                then=lambda count: self.notice.say(tr("import.done", count=count)),
                owner=self,
            )

    def do_export(self) -> None:
        name = "tezload-downloads.json"
        if path := pick_save_file(self, tr("action.export"), name, "JSON (*.json)"):
            self.control.bridge.call(
                "export_list",
                path,
                then=lambda count: self.notice.say(tr("export.done", count=count)),
                owner=self,
            )

    # ---- questions from the engine, one after the other ----

    def on_event(self, event) -> None:
        match event:
            case ev.ConfirmDownload():
                self._queue_question(event.download_id, lambda: self._make_confirm(event))
            case ev.BrowserDownloadStarted():
                self._started(event.download_id)
            case ev.LinkChecked():
                self._late_info(event)
            case ev.FileChangedOnServer():
                self._queue_question(event.download_id, lambda: self._make_changed(event))
            case ev.ChooseLinks():
                self._queue_question(None, lambda: ChooseLinksDialog(self.control, event))
            case ev.DownloadRemoved():
                if shown := self.progress.get(event.download_id):
                    shown.close()
                self._drop_questions(event.download_id)
            case ev.FinishCountdown():
                self._show_countdown(event)
            case ev.ExitRequested():
                self.exiting = True
                self.exit_wanted.emit()
            case ev.ShowWindow():
                self.show_up()
            case ev.BrowserConnected():
                self._show_status()
            case ev.ScanFinished() if event.clean is not True:
                row = self.model.get(event.download_id)
                name = shown_name(row.item) if row else ""
                kind = "error" if event.clean is False else "warn"
                self.notice.say(f"{name}: {tr_error(event.text)}", kind)

    def _queue_question(self, item_id: int | None, make: Callable[[], Dialog | None]) -> None:
        """Questions have no parent window: Windows hides those together with their parent."""
        if item_id is not None:
            self._drop_questions(item_id)  # only the newest question about a download counts
        self._waiting.append((item_id, make))
        if self._question:
            self._question[1].present()  # so the user sees why nothing new appears
        self._next_question()

    def _next_question(self) -> None:
        while self._question is None and self._waiting:
            item_id, make = self._waiting.popleft()
            dialog = make()
            if dialog is not None:
                self._question = (item_id, dialog)
                dialog.finished.connect(self._question_done)
                dialog.present()

    def _question_done(self, _result: int) -> None:
        self._question = None
        self._next_question()

    def _drop_questions(self, item_id: int) -> None:
        """The download is gone or was started, so nobody needs to answer any more."""
        self._waiting = deque(entry for entry in self._waiting if entry[0] != item_id)
        if self._question and self._question[0] == item_id:
            dialog = self._question[1]
            if isinstance(dialog, AddDialog):
                dialog.close_quietly()
            else:
                dialog.reject()

    def _make_confirm(self, event: ev.ConfirmDownload) -> Dialog | None:
        row = self.model.get(event.download_id)
        if row is None:
            return None
        return AddDialog.for_confirm(self.control, row.item, event.info, checking=event.checking)

    def _late_info(self, event: ev.LinkChecked) -> None:
        """The size came after the question. It is open, or it waits behind another one."""
        item_id = event.download_id
        if self._question and self._question[0] == item_id:
            if isinstance(self._question[1], AddDialog):
                self._question[1].late_info(event.info)
            return
        known = ev.ConfirmDownload(item_id, event.info)
        make = lambda: self._make_confirm(known)  # noqa: E731
        self._waiting = deque((i, make if i == item_id else old) for i, old in self._waiting)

    def _make_changed(self, event: ev.FileChangedOnServer) -> Dialog | None:
        row = self.model.get(event.download_id)
        return ask_file_changed(self.control, row.item, None) if row else None

    def _show_countdown(self, event: ev.FinishCountdown) -> None:
        if self._finish:
            self._finish.show_seconds(event.seconds)
        elif event.seconds:
            self._finish = FinishDialog(self.control, event.action, event.seconds)
            self._finish.finished.connect(self._countdown_closed)
            self._finish.present()

    def _countdown_closed(self, _result: int) -> None:
        self._finish = None

    def _status_changed(self, row, _old) -> None:
        if row.active:
            self._drop_questions(row.item.id)
        if row.item.status is Status.FAILED and needs_link(row.item):
            item_id = row.item.id
            text = f"{shown_name(row.item)}: {tr_error(row.item.error_text)}"
            slot = lambda: self.open_new_link(item_id)  # noqa: E731
            self.notice.say(text, "error", tr("action.new_link"), slot)

    # ---- clipboard ----

    def clipboard_changed(self) -> str | None:
        """Returns the link when it is worth offering. The tray shows it too."""
        if not self.control.settings.watch_clipboard:
            return None
        text = QGuiApplication.clipboard().text()
        url = clipboard_link(text, self.control.known_extensions())
        if not url or url in (self._offered, self.control.copied):
            return None
        self._offered = url
        self.notice.say(
            tr("clipboard.found", name=name_of(url)),
            action=tr("action.add"),
            slot=lambda: self.open_add(url),
        )
        return url

    # ---- closing ----

    def do_exit(self) -> None:
        saved = lost = 0
        for row in self.model.rows.values():
            if is_private(row.item):
                lost += row.item.status is not Status.COMPLETED
            else:
                saved += row.active
        lists = [item_id for item_id, _ in self._waiting if item_id is None]
        if self._question and self._question[0] is None:
            lists.append(None)
        if not (saved or lost or lists):
            self._exit()
            return
        details = [tr("exit.details")] if saved else []
        if lost:
            details.append(tr("exit.private"))
        if lists:
            details.append(tr("exit.lists"))
        confirm(
            self._home(),
            tr("exit.title"),
            tr("exit.text") if self.control.active_count() else tr("exit.open"),
            tr("exit.button"),
            self._exit,
            details="\n".join(details),
            danger=bool(lost or lists),
        )

    def _exit(self) -> None:
        self.exiting = True
        self.exit_wanted.emit()

    def closeEvent(self, event) -> None:
        app = QGuiApplication.instance()
        if self.exiting or app.isSavingSession():  # Windows is shutting down: never stop it
            event.accept()
            return
        event.ignore()
        if self.can_hide and self.control.settings.close_to_tray:
            self.hide()
            self.hidden_to_tray.emit()
        else:
            self.do_exit()
