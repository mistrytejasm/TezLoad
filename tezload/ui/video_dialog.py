"""Video and audio from a web page: look it up, pick a quality, download."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QHeaderView,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QProgressBar,
    QSizePolicy,
    QStackedWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from tezload.core.models import MediaFormat, MediaInfo, MediaOptions, RequestContext
from tezload.ipc.protocol import ProtocolError, check_url
from tezload.ui import formats, formatting
from tezload.ui.bridge import readable
from tezload.ui.controller import Controller
from tezload.ui.i18n import tr, tr_error
from tezload.ui.link_list import Link, LinkList
from tezload.ui.patterns import is_full_folder, with_scheme
from tezload.ui.widgets import (
    Dialog,
    FolderEdit,
    add_field,
    button,
    combo,
    form,
    label,
    named,
    row,
)

FORMAT = Qt.ItemDataRole.UserRole
GROUPS = ("both", "video", "audio")
START, WAIT, RESULT = range(3)


class VideoDialog(Dialog):
    def __init__(self, control: Controller, url: str = "", parent: QWidget | None = None):
        super().__init__(control.bridge, tr("video.title"), parent)
        self.control = control
        self.info: MediaInfo | None = None
        self._probe = None
        self.resize(860, 700)

        self.url = QLineEdit(placeholderText="https://")
        named(self.url, tr("video.link"))
        self.url.returnPressed.connect(self.look)
        self.search = button(tr("video.look"), self.look, "primary", "search")
        self.body.addLayout(row(self.url, self.search, stretch=0))

        self.pages = QStackedWidget()
        self.pages.addWidget(self._start_page())
        self.pages.addWidget(self._wait_page())
        self.pages.addWidget(self._result_page())
        self.body.addWidget(self.pages, 1)

        self.close_button = button(tr("button.close"), self.reject)
        self.later = button(tr("add.later"), lambda: self.submit(False), icon="clock")
        self.now = button(tr("add.now"), lambda: self.submit(True), "primary", "download")
        self.footer(self.close_button, None, self.later, self.now)
        self._go(START)
        if url:
            self.url.setText(url)
            self.look()
        self.url.setFocus()

    # ---- pages ----

    def _start_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        text = label(tr("video.help"), "muted")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(1)
        layout.addWidget(text)
        layout.addStretch(2)
        return page

    def _wait_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        text = label(tr("video.looking"), "heading")
        text.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bar = QProgressBar(minimum=0, maximum=0, textVisible=False)
        named(bar, tr("video.looking"))
        self.stop = button(tr("button.cancel"), self.cancel_look)
        layout.addStretch(1)
        layout.addWidget(text)
        layout.addWidget(bar)
        layout.addWidget(self.stop, 0, Qt.AlignmentFlag.AlignCenter)
        layout.addStretch(2)
        return page

    def _result_page(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)
        self.title = label("", "heading")
        layout.addWidget(self.title)

        # One video
        self.tree = QTreeWidget()
        self.tree.setObjectName("formats")
        named(self.tree, tr("video.formats"))
        self.tree.setRootIsDecorated(False)
        self.tree.setIndentation(12)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setHeaderLabels(
            [
                tr(f"video.{name}")
                for name in ("quality", "fps", "codec", "hdr", "type", "size", "note")
            ]
        )
        head = self.tree.header()
        head.setStretchLastSection(True)
        head.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        for column, width in enumerate((170, 60, 150, 75, 70, 105)):
            self.tree.setColumnWidth(column, width)
        self.tree.currentItemChanged.connect(self._picked)
        layout.addWidget(self.tree, 1)

        # A playlist
        self.entries = LinkList(("links.name", "links.length"), types=False)
        layout.addWidget(self.entries, 1)
        self.entries.changed.connect(self._enable)
        choices = [(tr("video.best"), ("video", None))]
        choices += [(tr("video.up_to", height=h), ("video", h)) for h in formats.QUALITIES]
        choices += [(tr("video.audio_only"), ("audio", None))]
        self.rule = combo(choices, ("video", 1080))
        self.rule.currentIndexChanged.connect(self._show_sound)

        self.sound = combo([])
        self.sound.currentIndexChanged.connect(self._say_pair)
        self.convert = combo(
            [
                (tr("video.keep_original"), None),
                *((tr("video.convert_to", type=t.upper()), t) for t in formats.AUDIO_FORMATS),
            ]
        )
        self.convert.currentIndexChanged.connect(self._say_pair)
        self.hint = label("", "muted")
        self.hint.setMinimumWidth(620)  # so its height is not planned for a narrow column
        self.hint.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)

        self.fields = form()
        add_field(self.fields, tr("video.rule"), self.rule)
        add_field(self.fields, tr("video.sound"), self.sound)
        add_field(self.fields, tr("video.audio_format"), self.convert)
        self.fields.addRow("", self.hint)
        self.name = QLineEdit(placeholderText=tr("video.name_hint"))
        add_field(self.fields, tr("add.name"), self.name)
        self.folder = FolderEdit(self.control.folder_for(None))
        add_field(self.fields, tr("add.folder"), self.folder, self.folder.edit)
        self.folder_edited = False
        self.folder.edited.connect(self._folder_was_edited)

        self.subtitles = QListWidget()
        named(self.subtitles, tr("video.subtitles"))
        self.automatic = QCheckBox(tr("video.automatic"))
        self.automatic.toggled.connect(self._fill_subtitles)
        self.thumbnail = QCheckBox(tr("video.thumbnail"))
        self.tags = QCheckBox(tr("video.tags"))
        self.no_subtitles = label(tr("video.no_subtitles"), "muted")
        left = QVBoxLayout()
        left.setSpacing(4)
        left.addWidget(label(tr("video.subtitles"), "heading"))
        left.addWidget(self.no_subtitles)
        left.addWidget(self.subtitles)
        left.addWidget(self.automatic)
        left.addStretch(1)
        self.subtitles.setFixedHeight(92)
        right = QVBoxLayout()
        right.setSpacing(4)
        right.addWidget(label(tr("video.extras"), "heading"))
        right.addWidget(self.thumbnail)
        right.addWidget(self.tags)
        right.addStretch(1)
        columns = row(left, right)
        columns.setStretch(0, 1)
        columns.setStretch(1, 1)
        layout.addLayout(self.fields)
        layout.addLayout(columns)
        return page

    def _go(self, page: int) -> None:
        self.pages.setCurrentIndex(page)
        self.later.setVisible(page == RESULT)
        self.now.setVisible(page == RESULT)
        self.search.setEnabled(page != WAIT)
        self.url.setReadOnly(page == WAIT)
        self.search.setDefault(page != RESULT)
        self.now.setDefault(page == RESULT)

    # ---- looking up ----

    def look(self) -> None:
        if self._probe:
            return
        url = with_scheme(self.url.text())
        try:
            check_url(url)
        except ProtocolError as err:
            self.show_error(tr_error(err.message))
            return
        self.clear_error()
        self._go(WAIT)
        self.stop.setFocus()

        def only_newest(slot):
            # An answer that is already on its way cannot be cancelled any more.
            return lambda result: slot(result) if self._probe is probe else None

        probe = self._probe = self.ask(
            "probe_media",
            url,
            RequestContext(),
            then=only_newest(self.show_info),
            fail=only_newest(self._look_failed),
        )

    def cancel_look(self) -> None:
        if self._probe:
            self._probe.cancel()
            self._probe = None
        self._go(START)
        self.url.setFocus()

    def _look_failed(self, err: BaseException) -> None:
        self._probe = None
        self._go(START)
        self.show_error(readable(err))

    def show_info(self, info: MediaInfo) -> None:
        self._probe = None
        self.info = info
        if not info.entries and not info.formats:
            self._go(START)
            self.show_error(tr("video.nothing"))
            return
        length = formatting.clock(info.duration)
        self.title.setText(f"{info.title}  ({length})" if length else info.title)
        playlist = bool(info.entries)
        self.tree.setVisible(not playlist)
        self.entries.setVisible(playlist)
        self.fields.setRowVisible(self.rule, playlist)
        self.fields.setRowVisible(self.name, not playlist)
        if playlist:
            self.entries.model.set_links(
                [Link(e.url, e.title, formatting.clock(e.duration)) for e in info.entries]
            )
        else:
            self._fill_tree(info)
        self.automatic.setVisible(playlist or any(s.automatic for s in info.subtitles))
        self._fill_subtitles()
        self._go(RESULT)
        self._show_sound()
        (self.entries.table if playlist else self.tree).setFocus()

    def _fill_tree(self, info: MediaInfo) -> None:
        self.tree.clear()
        wanted = formats.default_format(info.formats)
        for name in GROUPS:
            if name == "audio":
                items = formats.audio_choices(info.formats)
            else:
                items = formats.group(info.formats, name)
            if not items:
                continue
            head = QTreeWidgetItem([tr(f"video.group_{name}")])
            head.setFlags(Qt.ItemFlag.ItemIsEnabled)
            font = self.tree.font()
            font.setBold(True)
            head.setFont(0, font)
            self.tree.addTopLevelItem(head)
            head.setFirstColumnSpanned(True)
            for item in items:
                line = self._line(item)
                head.addChild(line)
                if item is wanted:
                    self.tree.setCurrentItem(line)
        self.tree.expandAll()
        if current := self.tree.currentItem():
            self.tree.scrollToItem(current, QAbstractItemView.ScrollHint.PositionAtCenter)

    @staticmethod
    def _line(item: MediaFormat) -> QTreeWidgetItem:
        size = formatting.size(item.size)
        if item.size and item.size_is_guess:
            size = f"~ {size}"
        note = " · ".join(filter(None, (item.language, item.note)))
        hdr = "" if item.group == "audio" else item.hdr or "SDR"
        fps = f"{item.fps:g}" if item.fps else ""
        line = QTreeWidgetItem(
            [formats.quality(item), fps, formats.codecs(item), hdr, item.ext.upper(), size, note]
        )
        line.setData(0, FORMAT, item)
        return line

    def _fill_subtitles(self) -> None:
        """For a playlist we do not know the languages, so the common ones are offered."""
        chosen = set(self._languages())
        self.subtitles.clear()
        found = {}
        if self.info and self.info.entries:
            found = {"en": "English", "hi": "हिन्दी", "gu": "ગુજરાતી"}
        elif self.info:
            for item in sorted(self.info.subtitles, key=lambda s: (s.automatic, s.language)):
                if not item.automatic or self.automatic.isChecked():
                    name = item.name or item.language
                    if item.automatic:
                        name = tr("video.automatic_name", name=name)
                    found.setdefault(item.language, name)
        for code, name in found.items():
            line = QListWidgetItem(f"{name} [{code}]")
            line.setData(FORMAT, code)
            line.setFlags(line.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            on = code in chosen
            line.setCheckState(Qt.CheckState.Checked if on else Qt.CheckState.Unchecked)
            self.subtitles.addItem(line)
        self.subtitles.setVisible(bool(found))
        self.no_subtitles.setVisible(not found)

    def _languages(self) -> list[str]:
        lines = [self.subtitles.item(i) for i in range(self.subtitles.count())]
        return [x.data(FORMAT) for x in lines if x.checkState() == Qt.CheckState.Checked]

    # ---- choosing ----

    def picked(self) -> MediaFormat | None:
        item = self.tree.currentItem()
        return item.data(0, FORMAT) if item else None

    def _picked(self) -> None:
        self._show_sound()

    def _folder_was_edited(self) -> None:
        self.folder_edited = True

    def _audio_only(self) -> bool:
        if self.info and self.info.entries:
            return self.rule.currentData()[0] == "audio"
        item = self.picked()
        return bool(item and item.group == "audio")

    def _show_sound(self, *_args) -> None:
        """Video without sound gets a sound format. Audio can be converted."""
        if self.info is None:
            return
        item = None if self.info.entries else self.picked()
        self.sound.blockSignals(True)
        self.sound.clear()
        if item and item.group == "video":
            for sound in formats.audio_choices(self.info.formats, item):
                parts = (
                    formats.quality(sound),
                    formats.codecs(sound),
                    sound.ext.upper(),
                    sound.language,
                    sound.note,
                )
                self.sound.addItem(" · ".join(filter(None, parts)), sound)
            self.sound.addItem(tr("video.no_sound"), None)
        self.sound.blockSignals(False)
        audio = self._audio_only()
        self.fields.setRowVisible(self.sound, self.sound.count() > 0)
        self.fields.setRowVisible(self.convert, audio)
        if not self.folder_edited:
            extension = "mp3" if audio else "mp4"
            category = self.control.category_for(extension)
            self.folder.set_path(self.control.folder_for(category))
        self._say_pair()
        self._enable()

    def _say_pair(self, *_args) -> None:
        text = ""
        if self._audio_only():
            if self.convert.currentData():
                text = tr("video.convert_hint")
            else:
                text = tr("video.original_hint")
        elif self.sound.count():
            sound = self.sound.currentData()
            text = tr("video.pair_hint") if sound else tr("video.silent_hint")
        self.hint.setText(text)
        self.hint.setVisible(bool(text))

    def _enable(self) -> None:
        if self.info is None:
            return
        if self.info.entries:
            count = len(self.entries.model.chosen())
            self.now.setText(tr("video.download_count", count=count))
            ready = count > 0
        else:
            self.now.setText(tr("add.now"))
            ready = self.picked() is not None
        self.now.setEnabled(ready)
        self.later.setEnabled(ready)

    def options(self) -> MediaOptions:
        audio = self._audio_only()
        result = MediaOptions(
            audio_only=audio,
            convert_audio=self.convert.currentData() if audio else None,
            subtitles=self._languages(),
            thumbnail=self.thumbnail.isChecked(),
            tags=self.tags.isChecked(),
        )
        result.automatic_subtitles = bool(result.subtitles) and self.automatic.isChecked()
        if self.info.entries:
            result.max_height = self.rule.currentData()[1]
        else:
            item = self.picked()
            result.format_ids = [item.id]
            if item.group == "video" and (sound := self.sound.currentData()):
                result.format_ids.append(sound.id)
        return result

    def submit(self, start_now: bool) -> None:
        entries = None
        if self.info.entries:
            chosen = {id(link) for link in self.entries.model.chosen()}
            links = self.entries.model.links
            entries = [place for place, link in enumerate(links) if id(link) in chosen]
        elif self.picked() is None:
            return
        folder = self.folder.path()
        if folder and not is_full_folder(folder):
            self.show_error(tr("add.bad_folder"))
            self.folder.edit.setFocus()
            return
        self.clear_error()
        self.now.setEnabled(False)
        self.later.setEnabled(False)
        self.ask(
            "add_media",
            self.info,
            self.options(),
            folder or None,
            entries,
            start_now,
            self.name.text().strip(),
            then=lambda ids: self._sent(ids, start_now),
            fail=self._send_failed,
        )

    def _sent(self, ids: list[int], start_now: bool) -> None:
        self.accept()
        if start_now and ids:  # of a playlist, only the first one starts now
            self.control.started.emit(ids[0])

    def _send_failed(self, err: BaseException) -> None:
        self._enable()
        self.show_error(readable(err))

    def done(self, result: int) -> None:
        if self._probe:
            self._probe.cancel()
            self._probe = None
        super().done(result)
