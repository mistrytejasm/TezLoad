"""The first start: language and look, download folder, browser extension."""

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QCheckBox, QLabel, QStackedWidget, QVBoxLayout, QWidget

from tezload.branding import APP_NAME
from tezload.ui import art, theme
from tezload.ui.bridge import readable
from tezload.ui.browser_setup import BrowserSetup
from tezload.ui.controller import Controller
from tezload.ui.i18n import set_language, tr
from tezload.ui.patterns import is_full_folder
from tezload.ui.settings_dialog import language_box, theme_box
from tezload.ui.widgets import Dialog, FolderEdit, add_field, button, form, label


class Wizard(Dialog):
    def __init__(self, control: Controller, parent: QWidget | None = None):
        super().__init__(control.bridge, tr("wizard.title"), parent)
        self.control = control
        self.resize(700, 600)
        now = control.settings
        self.new = replace(now)
        self.start_with_windows = now.start_with_windows
        self.pages: QStackedWidget | None = None
        self.back = button("", lambda: self._go(-1))
        self.next = button("", lambda: self._go(1), "primary")
        self.next.setDefault(True)
        self.skip = button("", self.finish)
        self.step = label("", "muted", wrap=False)
        self._build(0)
        self.footer(self.step, None, self.skip, self.back, self.next)

    def _build(self, place: int) -> None:
        """Made again after the language changed, so every text is in the new language."""
        if self.pages:
            self.body.removeWidget(self.pages)
            self.pages.hide()
            self.pages.deleteLater()
        self.setWindowTitle(tr("wizard.title"))
        self.pages = QStackedWidget()
        for page in (self._welcome(), self._folder(), self._browser(), self._ready()):
            self.pages.addWidget(page)
        self.body.addWidget(self.pages, 1)
        self.pages.setCurrentIndex(place)
        self._show_buttons()

    @staticmethod
    def _page(title: str, text: str) -> tuple[QWidget, QVBoxLayout]:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(12)
        layout.addWidget(label(title, "title"))
        layout.addWidget(label(text, "muted"))
        return page, layout

    def _welcome(self) -> QWidget:
        page, layout = self._page(tr("wizard.welcome", app=APP_NAME), tr("wizard.welcome_text"))
        picture = QLabel()
        logo = art.logo(192)
        logo.setDevicePixelRatio(2)
        picture.setPixmap(logo)
        picture.setAccessibleName(APP_NAME)
        layout.insertWidget(0, picture, 0, Qt.AlignmentFlag.AlignLeft)
        fields = form()
        self.language = add_field(fields, tr("settings.language"), language_box(self.new.language))
        self.theme = add_field(fields, tr("settings.theme"), theme_box(self.new.theme))
        self.language.activated.connect(self._language_picked)
        self.theme.activated.connect(self._theme_picked)
        layout.addSpacing(6)
        layout.addLayout(fields)
        layout.addStretch(1)
        return page

    def _folder(self) -> QWidget:
        page, layout = self._page(tr("wizard.folder"), tr("wizard.folder_text"))
        self.folder = FolderEdit(self.new.download_dir)
        fields = form()
        add_field(fields, tr("settings.folder"), self.folder, self.folder.edit)
        layout.addLayout(fields)
        self.startup = QCheckBox(tr("settings.start_with_windows"))
        self.startup.setChecked(self.start_with_windows)
        layout.addWidget(self.startup)
        layout.addStretch(1)
        return page

    def _browser(self) -> QWidget:
        page, layout = self._page(tr("wizard.browser"), tr("wizard.browser_text"))
        self.setup = BrowserSetup(self.control)
        layout.addWidget(self.setup)
        layout.addStretch(1)
        return page

    def _ready(self) -> QWidget:
        page, layout = self._page(tr("wizard.ready"), tr("wizard.ready_text"))
        for key in ("wizard.tip1", "wizard.tip2", "wizard.tip3"):
            layout.addWidget(label(f"•  {tr(key)}"))
        layout.addStretch(1)
        return page

    def _language_picked(self) -> None:
        self.new.language = self.language.currentData()
        self._keep()
        set_language(self.new.language)
        self._build(0)
        self.language.setFocus()

    def _theme_picked(self) -> None:
        self.new.theme = self.theme.currentData()
        theme.apply(self.new.theme)

    def _keep(self) -> None:
        self.new.download_dir = self.folder.path()
        self.start_with_windows = self.startup.isChecked()

    def _go(self, step: int) -> None:
        self._keep()
        place = self.pages.currentIndex()
        if place == 1 and step > 0 and not self._folder_fits():
            return
        self.clear_error()
        if place + step >= self.pages.count():
            self.finish()
            return
        self.pages.setCurrentIndex(place + step)
        self._show_buttons()

    def _folder_fits(self) -> bool:
        if is_full_folder(self.new.download_dir):
            return True
        self.show_error(tr("add.bad_folder"))
        return False

    def _show_buttons(self) -> None:
        place, count = self.pages.currentIndex(), self.pages.count()
        self.step.setText(tr("wizard.step", n=place + 1, count=count))
        self.back.setText(tr("button.back"))
        self.back.setVisible(place > 0)
        self.next.setText(tr("wizard.finish") if place == count - 1 else tr("button.next"))
        self.skip.setText(tr("wizard.skip"))
        self.skip.setVisible(place < count - 1)
        self.next.setFocus()

    def finish(self) -> None:
        """Skipping also saves what was chosen so far, and the wizard does not come back."""
        self._keep()
        if not self._folder_fits():
            self.pages.setCurrentIndex(1)
            self._show_buttons()
            return
        new = replace(
            self.control.settings,
            language=self.new.language,
            theme=self.new.theme,
            download_dir=self.new.download_dir,
            start_with_windows=self.start_with_windows,
            wizard_done=True,
        )
        self.next.setEnabled(False)
        self.control.save_settings(new, then=self.accept, fail=self._failed, owner=self)

    def _failed(self, err: BaseException) -> None:
        self.next.setEnabled(True)
        self.show_error(readable(err))

    def reject(self) -> None:
        """Closing it without finishing brings back the saved look and language."""
        now = self.control.settings
        set_language(now.language)
        theme.apply(now.theme)
        super().reject()
