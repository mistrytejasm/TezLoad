"""About, licences and the list of keyboard shortcuts."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget

from tezload.branding import APP_NAME, APP_VERSION, AUTHOR, COPYRIGHT, HOME_PAGE
from tezload.ui import art
from tezload.ui.i18n import tr
from tezload.ui.widgets import Dialog, button, label, row

LICENCES = (
    (APP_NAME, "PolyForm Noncommercial 1.0.0"),
    ("Python", "PSF License"),
    ("Qt, PySide6", "LGPL v3"),
    ("httpx, httpcore", "BSD 3-Clause"),
    ("certifi", "MPL 2.0"),
    ("keyring", "MIT"),
    ("yt-dlp", "Unlicense"),
    ("Deno", "MIT"),
    ("FFmpeg", "LGPL / GPL"),
)


class AboutDialog(Dialog):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(None, tr("about.title", app=APP_NAME), parent)
        self.setMinimumWidth(480)
        picture = QLabel()
        logo = art.logo(144)
        logo.setDevicePixelRatio(2)
        picture.setPixmap(logo)
        picture.setAccessibleName(APP_NAME)
        words = QVBoxLayout()
        words.addWidget(label(APP_NAME, "title"))
        words.addWidget(label(tr("about.version", version=APP_VERSION), "muted"))
        words.addWidget(label(tr("about.author", name=AUTHOR)))
        top = row(picture, words, stretch=1)
        top.setSpacing(16)
        self.body.addLayout(top)
        self.body.addWidget(label(tr("about.text")))
        home = label(tr("about.report", url=HOME_PAGE))
        home.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.body.addWidget(home)
        self.body.addWidget(label(COPYRIGHT, "muted"))
        self.body.addWidget(label(tr("about.licences"), "heading"))
        grid = QGridLayout()
        grid.setHorizontalSpacing(24)
        grid.setColumnStretch(1, 1)
        for place, (name, licence) in enumerate(LICENCES):
            grid.addWidget(label(name, wrap=False), place, 0)
            grid.addWidget(label(licence, "muted", wrap=False), place, 1)
        self.body.addLayout(grid)
        self.body.addWidget(label(tr("about.licences_text"), "muted"))
        self.body.addStretch(1)
        close = button(tr("button.close"), self.accept, "primary")
        close.setDefault(True)
        self.footer(None, close)
        # Qt forgets the extra lines of long texts, and would squeeze the rows of the table.
        self.ensurePolished()
        self.setMinimumHeight(self.layout().totalHeightForWidth(self.minimumWidth()))


class ShortcutsDialog(Dialog):
    """Made from the real actions, so it can never be out of date."""

    def __init__(self, actions: list[QAction], parent: QWidget | None = None):
        super().__init__(None, tr("shortcuts.title"), parent)
        self.resize(460, 560)
        inside = QWidget()
        grid = QGridLayout(inside)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(8)
        grid.setColumnStretch(0, 1)
        lines = [
            (a.text().rstrip("."), a.shortcut().toString(QKeySequence.SequenceFormat.NativeText))
            for a in actions
            if not a.shortcut().isEmpty()
        ]
        lines += [(tr("shortcuts.open"), "Enter"), (tr("shortcuts.toggle"), "Space")]
        for place, (text, keys) in enumerate(lines):
            grid.addWidget(label(text), place, 0)
            grid.addWidget(label(keys, "muted", wrap=False), place, 1, Qt.AlignmentFlag.AlignRight)
        grid.setRowStretch(len(lines), 1)
        scroll = QScrollArea(widgetResizable=True)
        scroll.setWidget(inside)
        self.body.addWidget(scroll, 1)
        close = button(tr("button.close"), self.accept, "primary")
        close.setDefault(True)
        self.footer(None, close)
