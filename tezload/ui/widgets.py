"""Small building blocks used by the main window and all dialogs."""

import html
import os
from collections.abc import Callable, Iterable

from PySide6.QtCore import QObject, QSize, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from tezload.branding import APP_NAME
from tezload.ui import art, theme
from tezload.ui.bridge import Bridge, readable
from tezload.ui.i18n import tr


def themed_icon(name: str, role: str = "text"):
    c = theme.colors()
    return art.icon(name, getattr(c, role), c.edge)


class Bindings(QObject):
    """Remembers which text and icon belongs where, so both can change while the window is open."""

    def __init__(self, parent: QObject):
        super().__init__(parent)
        self._texts: list[tuple[Callable, str, dict]] = []
        self._icons: list[tuple[Callable, str, str]] = []
        theme.notifier.changed.connect(self.refresh_icons)

    def text(self, setter: Callable[[str], object], key: str, **values) -> None:
        self._texts.append((setter, key, values))
        setter(tr(key, **values))

    def icon(self, setter: Callable, name: str, role: str = "text") -> None:
        self._icons.append((setter, name, role))
        setter(themed_icon(name, role))

    def refresh_texts(self) -> None:
        for setter, key, values in self._texts:
            setter(tr(key, **values))

    def refresh_icons(self) -> None:
        for setter, name, role in self._icons:
            setter(themed_icon(name, role))


def plain_tip(text: str) -> str:
    """Tooltips understand HTML by themselves. A file name must never be read as HTML."""
    return f"<span>{html.escape(text)}</span>" if "<" in text else text


def menu_text(text: str) -> str:
    """A "&" in a name must not become a keyboard shortcut."""
    return text.replace("&", "&&")


def label(text: str = "", role: str = "", wrap: bool = True) -> QLabel:
    result = QLabel(text)
    result.setTextFormat(Qt.TextFormat.PlainText)  # names come from the internet
    result.setWordWrap(wrap)
    if role:
        result.setProperty("role", role)
    return result


def set_role(widget: QWidget, role: str, name: str = "role") -> None:
    if widget.property(name) != role:
        widget.setProperty(name, role)
        widget.style().unpolish(widget)
        widget.style().polish(widget)


def button(text: str, slot: Callable | None = None, kind: str = "", icon: str = "") -> QPushButton:
    result = QPushButton(text)
    result.setAutoDefault(False)
    if kind:
        result.setProperty("kind", kind)
    if icon:
        role = {"primary": "on_accent", "danger": "bad"}.get(kind, "text")
        result.setIcon(themed_icon(icon, role))
        result.setIconSize(QSize(18, 18))
    if slot:
        result.clicked.connect(lambda: slot())
    return result


def named(widget, name: str, tip: str = ""):
    """Give a control the name that a screen reader says."""
    widget.setAccessibleName(name)
    if tip:
        widget.setToolTip(tip)
        widget.setAccessibleDescription(tip)
    return widget


def row(*items, stretch: int | None = None) -> QHBoxLayout:
    """Widgets side by side. None is an empty space that grows."""
    result = QHBoxLayout()
    result.setContentsMargins(0, 0, 0, 0)
    result.setSpacing(8)
    for index, item in enumerate(items):
        if item is None:
            result.addStretch(1)
        elif isinstance(item, QWidget):
            result.addWidget(item, 1 if index == stretch else 0)
        else:
            result.addLayout(item, 1 if index == stretch else 0)
    return result


def form() -> QFormLayout:
    result = QFormLayout()
    result.setContentsMargins(0, 0, 0, 0)
    result.setHorizontalSpacing(14)
    result.setVerticalSpacing(10)
    result.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
    result.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
    return result


def add_field(layout: QFormLayout, text: str, widget: QWidget, focus: QWidget | None = None):
    """A form row. The label is also the accessible name of the control."""
    caption = label(text, wrap=False)
    target = focus or widget
    caption.setBuddy(target)
    if not target.accessibleName():
        target.setAccessibleName(text)
    layout.addRow(caption, widget)
    return widget


def combo(items: Iterable[tuple[str, object]], current=None) -> QComboBox:
    result = QComboBox()
    for text, value in items:
        result.addItem(text, value)
    choose(result, current)
    return result


def choose(box: QComboBox, value) -> None:
    """Select by value. Qt's findData does not compare Python objects reliably."""
    for index in range(box.count()):
        if box.itemData(index) == value:
            box.setCurrentIndex(index)
            return


def line() -> QFrame:
    result = QFrame()
    result.setObjectName("line")
    result.setFixedHeight(1)
    return result


def pick_folder(parent: QWidget, start: str) -> str:
    return QFileDialog.getExistingDirectory(parent, tr("folder.choose"), start)


def pick_open_file(parent: QWidget, title: str, kinds: str) -> str:
    return QFileDialog.getOpenFileName(parent, title, "", kinds)[0]


def pick_save_file(parent: QWidget, title: str, name: str, kinds: str) -> str:
    return QFileDialog.getSaveFileName(parent, title, name, kinds)[0]


class FolderEdit(QWidget):
    edited = Signal()  # only when the user changed it

    def __init__(self, path: str = ""):
        super().__init__()
        self.edit = QLineEdit(path)
        self.edit.textEdited.connect(self.edited)
        self.browse = button(tr("folder.browse"), self._pick, icon="folder")
        named(self.browse, tr("folder.choose"))
        self.setLayout(row(self.edit, self.browse, stretch=0))
        self.setFocusProxy(self.edit)

    def path(self) -> str:
        return self.edit.text().strip()

    def set_path(self, path: str) -> None:
        self.edit.setText(path)
        self.edit.setCursorPosition(0)

    def _pick(self) -> None:
        if found := pick_folder(self, self.path()):
            self.set_path(os.path.normpath(found))
            self.edited.emit()


class Notice(QFrame):
    """A coloured line with a message, an optional button and a close button."""

    def __init__(self, closable: bool = True):
        super().__init__()
        self.setObjectName("notice")
        self.setProperty("kind", "")
        self.text = label()
        self.action = button("", self._act)
        self.close_button = button("", self.hide, kind="flat", icon="close")
        self._closable = closable
        self._slot: Callable | None = None
        layout = row(self.text, self.action, self.close_button, stretch=0)
        layout.setContentsMargins(12, 6, 8, 6)
        self.setLayout(layout)
        self.hide()

    def say(self, text: str, kind: str = "", action: str = "", slot: Callable | None = None):
        set_role(self, kind, "kind")
        self.text.setText(text)
        self.text.setAccessibleName(text)
        self._slot = slot
        self.action.setText(action)
        self.action.setVisible(bool(action))
        self.close_button.setIcon(themed_icon("close"))
        named(self.close_button, tr("button.dismiss"), tr("button.dismiss"))
        self.close_button.setVisible(self._closable)
        self.show()

    def _act(self) -> None:
        self.hide()
        if self._slot:
            self._slot()


class Dialog(QDialog):
    """Base of all dialogs. They never block: open them with show() and listen to `finished`."""

    def __init__(self, bridge: Bridge | None, title: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.bridge = bridge
        self.setWindowTitle(title if APP_NAME in title else f"{title} - {APP_NAME}")
        self.setWindowIcon(art.app_icon())
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowFlag(Qt.WindowType.WindowContextHelpButtonHint, False)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 18, 20, 16)
        outer.setSpacing(14)
        self.notice = Notice(closable=False)
        outer.addWidget(self.notice)
        self.body = QVBoxLayout()
        self.body.setSpacing(12)
        outer.addLayout(self.body, 1)

    def footer(self, *items) -> QHBoxLayout:
        """Buttons at the bottom. None is the empty space between left and right."""
        layout = row(*items)
        self.layout().addLayout(layout)
        return layout

    def show_error(self, text: str) -> None:
        self.notice.say(text, "error")

    def clear_error(self) -> None:
        self.notice.hide()

    def ask(self, name: str, *args, then=None, fail=None):
        """Call the engine for this dialog. Errors appear at the top unless `fail` is given."""
        return self.bridge.call(
            name,
            *args,
            then=then,
            fail=fail or (lambda err: self.show_error(readable(err))),
            owner=self,
        )

    def present(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()


class Question(Dialog):
    """Asks one thing. `answered(key, box_is_checked)`; closing it gives the key "cancel"."""

    answered = Signal(str, bool)

    def __init__(
        self,
        title: str,
        text: str,
        choices: list[tuple[str, str, str]],
        parent: QWidget | None = None,
        check: str = "",
        details: str = "",
    ):
        super().__init__(None, title, parent)
        self._answer = "cancel"
        self.setMinimumWidth(440)
        self.body.addWidget(label(text, "heading"))
        if details:
            self.body.addWidget(label(details))
        self.box = QCheckBox(check)
        self.box.setVisible(bool(check))
        self.body.addWidget(self.box)
        self.body.addStretch(1)
        self.buttons: dict[str, QPushButton] = {}
        for key, caption, kind in choices:
            self.buttons[key] = button(caption, lambda key=key: self._choose(key), kind)
        self.footer(None, *self.buttons.values())
        first = self.buttons.get("cancel") or next(iter(self.buttons.values()))
        safe = next((b for b in self.buttons.values() if b.property("kind") == "primary"), first)
        safe.setDefault(True)
        safe.setFocus()
        self.finished.connect(lambda _: self.answered.emit(self._answer, self.box.isChecked()))

    def showEvent(self, event) -> None:
        for item in self.buttons.values():  # never cut off a text, in any language
            item.ensurePolished()
            item.setMinimumWidth(item.sizeHint().width())
        super().showEvent(event)
        self.layout().activate()
        self.resize(self.size().expandedTo(self.layout().minimumSize()))

    def _choose(self, key: str) -> None:
        self._answer = key
        self.accept()


def confirm(parent, title: str, text: str, yes: str, slot: Callable, details="", danger=True):
    """Ask before something that cannot be undone. Cancel is the default button."""
    kind = "danger" if danger else "primary"
    question = Question(
        title,
        text,
        [("cancel", tr("button.cancel"), ""), ("yes", yes, kind)],
        parent,
        details=details,
    )
    question.answered.connect(lambda key, _: slot() if key == "yes" else None)
    question.setWindowModality(Qt.WindowModality.WindowModal)
    question.present()
    return question
