from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QVBoxLayout, QWidget

from archy.i18n import tr
from archy.ui import soft_dialog

# The overview of every keyboard shortcut, grouped, in two columns. The window
# builds the rows from its own actions (main_window/actions.py,
# _shortcut_sections), so a shortcut shown here is the one that works.

Row = tuple[str, str]  # (what it does, the keys as the platform writes them)
Section = tuple[str, list[Row]]  # (title, rows)


def _section(title: str, rows: list[Row]) -> QWidget:
    box = QWidget()
    grid = QGridLayout(box)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(16)
    grid.setVerticalSpacing(6)
    head = QLabel(title)
    head.setObjectName("settingsSection")
    grid.addWidget(head, 0, 0, 1, 2)
    for row, (label, keys) in enumerate(rows, start=1):
        what = QLabel(label)
        what.setWordWrap(True)
        key = QLabel(keys)
        key.setObjectName("shortcutKeys")
        key.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(what, row, 0)
        grid.addWidget(
            key, row, 1, alignment=Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        )
    grid.setColumnStretch(0, 1)
    return box


def build(sections: list[Section]) -> QWidget:
    """The overview's body: the sections split over two columns."""
    body = QWidget()
    row = QHBoxLayout(body)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(28)
    half = (len(sections) + 1) // 2
    for part in (sections[:half], sections[half:]):
        col = QVBoxLayout()
        col.setSpacing(18)
        for title, rows in part:
            col.addWidget(_section(title, rows))
        col.addStretch(1)
        row.addLayout(col, stretch=1)
    return body


def show(parent: QWidget, sections: list[Section]) -> None:
    dialog = soft_dialog.SoftDialog(parent, tr("shortcuts.title"))
    dialog.setObjectName("shortcutsDialog")
    dialog.add_body_widget(build(sections))
    dialog.add_button(tr("button.close"), None, primary=True)
    dialog.set_min_width(840)
    dialog.exec()
