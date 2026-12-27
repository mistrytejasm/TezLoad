"""Which file types belong to which folder."""

import re
from dataclasses import replace

from PySide6.QtWidgets import QLineEdit, QPlainTextEdit, QVBoxLayout

from tezload.core.models import Category
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr
from tezload.ui.queues_dialog import ListEditor
from tezload.ui.widgets import FolderEdit, add_field, form, label


def read_extensions(text: str) -> list[str]:
    """ "ZIP, .rar *.7z" becomes zip, rar and 7z."""
    parts = re.split(r"[\s,;]+", text.lower())
    clean = [part.lstrip("*").lstrip(".") for part in parts]
    return list(dict.fromkeys(part for part in clean if part))


class CategoriesDialog(ListEditor):
    save_name, delete_name = "save_category", "delete_category"

    def __init__(self, control: Controller, category_id: int | None = None, parent=None):
        super().__init__(control, tr("categories.title"), parent)
        self.resize(740, 440)
        self.start_with(control.categories, category_id)

    def build_form(self) -> None:
        outer = QVBoxLayout(self.panel)
        outer.setContentsMargins(8, 0, 8, 0)
        fields = form()
        outer.addLayout(fields)
        self.name = QLineEdit(maxLength=80)
        add_field(fields, tr("categories.name"), self.name)
        self.extensions = QPlainTextEdit()
        self.extensions.setTabChangesFocus(True)
        self.extensions.setPlaceholderText("zip, rar, 7z")
        self.extensions.setMaximumHeight(100)
        add_field(fields, tr("categories.types"), self.extensions)
        self.folder = FolderEdit()
        add_field(fields, tr("categories.folder"), self.folder, self.folder.edit)
        outer.addWidget(label(tr("categories.folder_help"), "muted"))
        outer.addStretch(1)

    def title_of(self, draft: Category) -> str:
        return draft.name

    def new_draft(self) -> Category:
        used = {draft.name for draft in self.drafts}
        number = next(n for n in range(1, 10_000) if tr("categories.new_name", n=n) not in used)
        name = tr("categories.new_name", n=number)
        return Category(name, [], name)

    def can_delete(self, draft: Category) -> bool:
        return True

    def show_draft(self, draft: Category) -> None:
        self.name.setText(draft.name)
        self.extensions.setPlainText(", ".join(draft.extensions))
        self.folder.set_path(draft.folder)

    def read_draft(self, draft: Category) -> Category:
        return replace(
            draft,
            name=self.name.text().strip(),
            extensions=read_extensions(self.extensions.toPlainText()),
            folder=self.folder.path(),
        )

    def problem(self, draft: Category) -> str:
        if not draft.name:
            return tr("editor.no_name")
        if not draft.folder:
            return tr("categories.no_folder")
        if ".." in re.split(r"[\\/]", draft.folder):
            return tr("categories.bad_folder")
        return ""
