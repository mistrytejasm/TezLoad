"""Our own colours, for light and dark, and the style sheet made from them."""

from dataclasses import dataclass

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPalette
from PySide6.QtWidgets import QApplication

from tezload import config
from tezload.ui.art import ICONS


@dataclass(frozen=True, slots=True)
class Colors:
    dark: bool
    window: str
    side: str
    surface: str
    raised: str
    line: str
    edge: str  # border of inputs, visible enough to find them
    text: str
    muted: str
    accent: str
    accent_hover: str
    on_accent: str
    chosen: str  # background of a selected row
    good: str
    warn: str
    bad: str
    bad_back: str
    warn_back: str


LIGHT = Colors(
    dark=False,
    window="#F4F7F9",
    side="#E9EFF2",
    surface="#FFFFFF",
    raised="#EDF2F5",
    line="#DCE3E8",
    edge="#8795A3",
    text="#16212B",
    muted="#53626F",
    accent="#0B7A75",
    accent_hover="#096661",
    on_accent="#FFFFFF",
    chosen="#D3ECE9",
    good="#1B7A3D",
    warn="#8F5600",
    bad="#B3261E",
    bad_back="#FBE9E7",
    warn_back="#FFF3DC",
)
DARK = Colors(
    dark=True,
    window="#12181D",
    side="#0E1317",
    surface="#192127",
    raised="#232D35",
    line="#2B3740",
    edge="#66788A",
    text="#E7EDF2",
    muted="#A0AFBC",
    accent="#38CFC0",
    accent_hover="#62DDD1",
    on_accent="#06231F",
    chosen="#1D4A4A",
    good="#6BD48E",
    warn="#F2BD5C",
    bad="#FF9A90",
    bad_back="#43211F",
    warn_back="#3D3018",
)


class _Notifier(QObject):
    changed = Signal()


notifier = _Notifier()
_wanted = "system"
_colors = LIGHT


def colors() -> Colors:
    return _colors


def wanted() -> str:
    return _wanted


def _system_is_dark() -> bool:
    return QGuiApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark


def apply(wanted: str) -> None:
    """wanted: system, light or dark."""
    global _wanted, _colors
    _wanted = wanted if wanted in ("light", "dark") else "system"
    hints = QGuiApplication.styleHints()
    # This also gives the title bars and the system dialogs the right colour.
    if _wanted == "system":
        hints.unsetColorScheme()
        dark = _system_is_dark()
    else:
        dark = _wanted == "dark"
        hints.setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
    _colors = DARK if dark else LIGHT
    app = QApplication.instance()
    app.setPalette(_palette(_colors))
    app.setStyleSheet(style_sheet(_colors))
    notifier.changed.emit()


def setup(app: QApplication) -> None:
    app.setStyle("Fusion")
    font = QFont("Segoe UI", 10)
    # Hindi and Gujarati letters come from this Windows font.
    font.setFamilies(["Segoe UI", "Nirmala UI"])
    if not config.WINDOWS:  # the font of the desktop; Linux finds the other letters by itself
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
        font.setPointSizeF(10)
    app.setFont(font)
    app.styleHints().colorSchemeChanged.connect(_system_changed)


def _system_changed() -> None:
    if _wanted == "system" and _system_is_dark() != _colors.dark:
        apply("system")


def _palette(c: Colors) -> QPalette:
    result = QPalette()
    roles = QPalette.ColorRole
    for role, value in {
        roles.Window: c.window,
        roles.WindowText: c.text,
        roles.Base: c.surface,
        roles.AlternateBase: c.raised,
        roles.Text: c.text,
        roles.Button: c.raised,
        roles.ButtonText: c.text,
        roles.BrightText: c.bad,
        roles.ToolTipBase: c.surface,
        roles.ToolTipText: c.text,
        roles.PlaceholderText: c.muted,
        roles.Highlight: c.accent,
        roles.HighlightedText: c.on_accent,
        roles.Link: c.accent,
        roles.Light: c.surface,
        roles.Midlight: c.raised,
        roles.Mid: c.line,
        roles.Dark: c.edge,
        roles.Shadow: "#000000",
        roles.Accent: c.accent,
    }.items():
        result.setColor(role, QColor(value))
    for role in (roles.WindowText, roles.Text, roles.ButtonText):
        result.setColor(QPalette.ColorGroup.Disabled, role, QColor(c.edge))
    return result


def style_sheet(c: Colors) -> str:
    folder = ICONS.as_posix()
    tick = f"{folder}/check-{'dark' if c.dark else 'light'}.svg"
    dot = f"{folder}/dot-{'dark' if c.dark else 'light'}.svg"
    return f"""
QWidget {{ color: {c.text}; }}
QMainWindow, QDialog {{ background: {c.window}; }}
QToolTip {{ background: {c.surface}; color: {c.text}; border: 1px solid {c.edge}; padding: 4px; }}

QLabel, QCheckBox, QRadioButton {{ background: transparent; }}
QLabel[role="title"] {{ font-size: 15pt; font-weight: 600; }}
QLabel[role="heading"] {{ font-size: 11pt; font-weight: 600; }}
QLabel[role="muted"] {{ color: {c.muted}; }}
QLabel[role="error"] {{ color: {c.bad}; }}
QLabel[role="good"] {{ color: {c.good}; font-weight: 600; }}
QLabel[role="big"] {{ font-size: 32pt; font-weight: 600; }}

QPushButton {{
  background: {c.surface}; border: 1px solid {c.edge}; border-radius: 6px;
  padding: 6px 14px; min-height: 18px;
}}
QPushButton:hover {{ background: {c.raised}; }}
QPushButton:pressed {{ background: {c.line}; }}
QPushButton:focus {{ border: 2px solid {c.accent}; padding: 5px 13px; }}
QPushButton:disabled {{ color: {c.edge}; border-color: {c.line}; background: {c.window}; }}
QPushButton[kind="primary"] {{
  background: {c.accent}; color: {c.on_accent}; border: 1px solid {c.accent}; font-weight: 600;
}}
QPushButton[kind="primary"]:hover {{ background: {c.accent_hover}; }}
QPushButton[kind="primary"]:focus {{ border: 2px solid {c.text}; }}
QPushButton[kind="primary"]:disabled {{
  background: {c.line}; color: {c.muted}; border-color: {c.line};
}}
QPushButton[kind="danger"] {{ color: {c.bad}; border-color: {c.bad}; font-weight: 600; }}
QPushButton[kind="danger"]:hover {{ background: {c.bad_back}; }}
QPushButton[kind="danger"]:disabled {{ color: {c.edge}; border-color: {c.line}; }}
QPushButton[kind="flat"] {{ background: transparent; border: 1px solid transparent; }}
QPushButton[kind="flat"]:hover {{ background: {c.raised}; }}
QPushButton[kind="flat"]:focus {{ border: 2px solid {c.accent}; }}
QPushButton[kind="huge"] {{
  background: {c.bad}; color: {c.window}; border: 1px solid {c.bad};
  font-size: 16pt; font-weight: 600; padding: 14px 40px;
}}
QPushButton[kind="huge"]:focus {{ border: 3px solid {c.text}; padding: 12px 38px; }}

QLineEdit, QPlainTextEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTimeEdit, QDateEdit {{
  background: {c.surface}; border: 1px solid {c.edge}; border-radius: 6px;
  padding: 5px 8px; min-height: 18px;
  selection-background-color: {c.accent}; selection-color: {c.on_accent};
}}
QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus,
QTimeEdit:focus, QDateEdit:focus {{ border: 2px solid {c.accent}; padding: 4px 7px; }}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled, QDoubleSpinBox:disabled,
QTimeEdit:disabled, QDateEdit:disabled {{
  color: {c.edge}; background: {c.window}; border-color: {c.line};
}}
QLineEdit:read-only {{ background: {c.raised}; border-color: {c.line}; }}
QComboBox::drop-down, QDateEdit::drop-down {{
  subcontrol-origin: border; subcontrol-position: center right; border: none; width: 26px;
}}
QComboBox::down-arrow, QDateEdit::down-arrow {{
  image: url("{folder}/arrow-down.svg"); width: 14px; height: 14px; }}
QComboBox QAbstractItemView {{
  background: {c.surface}; border: 1px solid {c.edge}; outline: none;
  selection-background-color: {c.chosen}; selection-color: {c.text};
}}
QAbstractSpinBox::up-button, QAbstractSpinBox::down-button {{
  subcontrol-origin: border; width: 22px; border: none; background: transparent;
}}
QAbstractSpinBox::up-button {{ subcontrol-position: top right; margin-top: 2px; }}
QAbstractSpinBox::down-button {{ subcontrol-position: bottom right; margin-bottom: 2px; }}
QAbstractSpinBox::up-arrow {{ image: url("{folder}/arrow-up.svg"); width: 12px; height: 12px; }}
QAbstractSpinBox::down-arrow {{
  image: url("{folder}/arrow-down.svg"); width: 12px; height: 12px;
}}

QCheckBox, QRadioButton {{ spacing: 8px; padding: 3px; border: 1px solid transparent; }}
QCheckBox:focus, QRadioButton:focus {{ border: 1px solid {c.accent}; border-radius: 4px; }}
QCheckBox:disabled, QRadioButton:disabled {{ color: {c.edge}; }}
QCheckBox::indicator, QRadioButton::indicator, QAbstractItemView::indicator {{
  width: 15px; height: 15px; border: 1px solid {c.edge}; background: {c.surface};
}}
QCheckBox::indicator, QAbstractItemView::indicator {{ border-radius: 4px; }}
QRadioButton::indicator {{ border-radius: 8px; }}
QCheckBox::indicator:checked, QAbstractItemView::indicator:checked {{
  background: {c.accent}; border-color: {c.accent}; image: url("{tick}");
}}
QRadioButton::indicator:checked {{
  background: {c.accent}; border-color: {c.accent}; image: url("{dot}");
}}
QCheckBox::indicator:disabled {{ background: {c.line}; border-color: {c.line}; }}

QMenuBar {{ background: {c.window}; padding: 2px 6px; }}
QMenuBar::item {{ background: transparent; padding: 5px 10px; border-radius: 4px; }}
QMenuBar::item:selected {{ background: {c.raised}; }}
QMenu {{ background: {c.surface}; border: 1px solid {c.edge}; padding: 5px; }}
QMenu::item {{ padding: 6px 26px 6px 10px; border-radius: 4px; }}
QMenu::item:selected {{ background: {c.chosen}; }}
QMenu::item:disabled {{ color: {c.edge}; }}
QMenu::icon {{ padding-left: 6px; }}
QMenu::separator {{ height: 1px; background: {c.line}; margin: 5px 8px; }}

QToolBar {{ background: {c.window}; border: none; spacing: 4px; padding: 6px 10px; }}
QToolBar::separator {{ width: 1px; background: {c.line}; margin: 6px 5px; }}
QToolButton {{
  background: transparent; border: 1px solid transparent; border-radius: 6px; padding: 6px 9px;
}}
QToolButton:hover {{ background: {c.raised}; }}
QToolButton:pressed {{ background: {c.line}; }}
QToolButton:focus {{ border-color: {c.accent}; }}
QToolButton:disabled {{ color: {c.edge}; }}
QToolButton#primary {{ background: {c.accent}; color: {c.on_accent}; font-weight: 600; }}
QToolButton#primary:hover {{ background: {c.accent_hover}; }}
QToolButton#primary:focus {{ border-color: {c.text}; }}
QToolButton::menu-indicator {{ image: none; }}

QAbstractItemView {{ background: {c.surface}; outline: none; }}
QTableView, QTreeView, QListView {{
  border: 1px solid {c.line}; border-radius: 8px;
  selection-background-color: {c.chosen}; selection-color: {c.text};
}}
QTableView::item, QTreeView::item, QListView::item {{ padding: 4px 6px; border: none; }}
QTableView::item:selected, QTreeView::item:selected, QListView::item:selected {{
  background: {c.chosen}; color: {c.text};
}}
QTreeView::item:hover:!selected, QListView::item:hover:!selected {{ background: {c.raised}; }}
QTableView:focus, QTreeView#formats:focus, QListView:focus {{ border-color: {c.accent}; }}
QHeaderView {{ background: transparent; border: none; }}
QHeaderView::section {{
  background: {c.surface}; color: {c.muted}; border: none; border-bottom: 1px solid {c.line};
  padding: 7px 8px; font-weight: 600;
}}
QHeaderView::section:first {{ border-top-left-radius: 7px; }}
QHeaderView::section:last {{ border-top-right-radius: 7px; }}
QHeaderView::section:hover {{ color: {c.text}; }}
QHeaderView::up-arrow {{ image: url("{folder}/arrow-up.svg"); width: 12px; height: 12px; }}
QHeaderView::down-arrow {{ image: url("{folder}/arrow-down.svg"); width: 12px; height: 12px; }}

QTreeView#sidebar {{ background: {c.side}; border: none; border-radius: 0; padding: 4px; }}
QTreeView#sidebar::item {{ padding: 5px 4px; }}
QTreeView#sidebar::item:hover:!selected {{ background: {c.raised}; }}
QTreeView#sidebar::item:selected:focus {{ border: 1px solid {c.accent}; }}
QListView#pages {{ background: {c.side}; border: none; border-radius: 8px; padding: 4px; }}
QListView#pages::item {{ padding: 9px 8px; border-radius: 6px; }}

QFrame#card {{ background: {c.surface}; border: 1px solid {c.line}; border-radius: 8px; }}
QFrame#notice {{ background: {c.chosen}; border: none; border-radius: 6px; }}
QFrame#notice[kind="error"] {{ background: {c.bad_back}; }}
QFrame#notice[kind="warn"] {{ background: {c.warn_back}; }}
QFrame#line {{ background: {c.line}; border: none; max-height: 1px; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QStatusBar {{ background: {c.side}; color: {c.muted}; }}
QStatusBar::item {{ border: none; }}
QStatusBar QLabel {{ color: {c.muted}; padding: 3px 8px; }}
QStatusBar QPushButton {{ padding: 3px 10px; }}
QSplitter::handle {{ background: {c.window}; }}
QSplitter::handle:hover {{ background: {c.accent}; }}
QProgressBar {{
  background: {c.raised}; border: none; border-radius: 4px; height: 8px; max-height: 8px;
}}
QProgressBar::chunk {{ background: {c.accent}; border-radius: 4px; }}
QScrollBar:vertical {{ background: transparent; width: 12px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 0; }}
QScrollBar::handle {{ background: {c.edge}; border-radius: 4px; margin: 2px; }}
QScrollBar::handle:vertical {{ min-height: 30px; }}
QScrollBar::handle:horizontal {{ min-width: 30px; }}
QScrollBar::handle:hover {{ background: {c.muted}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""
