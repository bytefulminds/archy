from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from archy.i18n import tr
from archy.ui.elided_label import ElidedLabel

# Before an extraction: a sheet over the window (from the toolbar down on
# macOS, centred elsewhere) that says what will be extracted and where to, with
# the folder to choose and whether to show it when done. Extract starts it in
# the background; the toolbar's ring shows how far it is.

_MAC = sys.platform == "darwin"


def reveal_label() -> str:
    """ "Show in Finder" / "Show in Explorer" / "Open the folder", as the
    platform calls it."""
    if _MAC:
        return tr("extract.reveal_mac")
    if sys.platform == "win32":
        return tr("extract.reveal_win")
    return tr("extract.reveal_other")


class ExtractSheet(QWidget):
    """The dimmed window with the extraction card."""

    def __init__(
        self,
        parent: QWidget,
        *,
        title: str,
        summary: str,
        dest: str,
        reveal: bool,
        top: int,
        on_choose,  # noqa: ANN001 - (current: str) -> str | None
        on_extract,  # noqa: ANN001 - (dest: str, reveal: bool) -> None
        on_cancel,  # noqa: ANN001 - () -> None
    ) -> None:
        super().__init__(parent)
        self.setObjectName("extractSheet")
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._top = top
        self._on_choose = on_choose
        self._on_extract = on_extract
        self._on_cancel = on_cancel

        self._card = QFrame(self)
        self._card.setObjectName("sheetCard")
        col = QVBoxLayout(self._card)
        col.setContentsMargins(20, 18, 20, 16)
        col.setSpacing(10)

        heading = QLabel(title)
        heading.setObjectName("sheetTitle")
        sub = QLabel(summary)
        sub.setObjectName("sheetText")
        sub.setWordWrap(True)
        col.addWidget(heading)
        col.addWidget(sub)

        to = QLabel(tr("progress.dest"))
        to.setObjectName("sheetLabel")
        col.addSpacing(4)
        col.addWidget(to)
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        box = QFrame()
        box.setObjectName("sheetPath")
        box_layout = QHBoxLayout(box)
        box_layout.setContentsMargins(8, 0, 8, 0)
        self.path = ElidedLabel(dest, Qt.TextElideMode.ElideMiddle)
        self.path.setObjectName("sheetPathText")
        box_layout.addWidget(self.path)
        choose = QPushButton(tr("extract.choose"))
        choose.clicked.connect(self._choose)
        row.addWidget(box, stretch=1)
        row.addWidget(choose)
        col.addLayout(row)

        self.reveal = QCheckBox(tr("extract.reveal_when_done", action=reveal_label()))
        self.reveal.setObjectName("dialogCheck")
        self.reveal.setChecked(reveal)
        col.addWidget(self.reveal)

        buttons = QHBoxLayout()
        buttons.setContentsMargins(0, 8, 0, 0)
        buttons.setSpacing(8)
        buttons.addStretch(1)
        cancel = QPushButton(tr("progress.cancel"))
        cancel.clicked.connect(self.cancel)
        self.extract_button = QPushButton(tr("extract.start"))
        self.extract_button.setObjectName("primaryAction")
        self.extract_button.setDefault(True)
        self.extract_button.clicked.connect(self.confirm)
        buttons.addWidget(cancel)
        buttons.addWidget(self.extract_button)
        col.addLayout(buttons)

        for keys, slot in (("Esc", self.cancel), ("Return", self.confirm), ("Enter", self.confirm)):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)
        self.hide()

    # ------------------------------------------------------------ actions
    def dest(self) -> str:
        return self.path.full_text()

    def set_dest(self, dest: str) -> None:
        self.path.setText(dest)
        self.extract_button.setEnabled(bool(dest))

    def _choose(self) -> None:
        chosen = self._on_choose(self.dest())
        if chosen:
            self.set_dest(chosen)

    def confirm(self) -> None:
        if self.dest():
            self._on_extract(self.dest(), self.reveal.isChecked())

    def cancel(self) -> None:
        self._on_cancel()

    # ------------------------------------------------------------ layout
    def place(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.setGeometry(parent.rect())
        width = min(480, self.width() - 32)
        self._card.setFixedWidth(width)
        self._card.adjustSize()
        height = self._card.sizeHint().height()
        # macOS: hangs from the toolbar like a sheet; elsewhere centred.
        y = self._top if _MAC else max(self._top, (self.height() - height) // 2)
        self._card.setGeometry((self.width() - width) // 2, y, width, height)
        self.raise_()

    def open_sheet(self) -> None:
        self.place()
        self.show()
        self.raise_()
        self.extract_button.setFocus()

    def paintEvent(self, _event) -> None:  # noqa: ANN001, N802 - Qt override
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 60))

    def mousePressEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        event.accept()  # a click beside the card does nothing: the sheet stays
