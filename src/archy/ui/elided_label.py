from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget


class ElidedLabel(QLabel):
    """A label that shortens its text ("holi…2026.zip") when there is not
    room for all of it, with the whole text in the tooltip. It asks for the
    width of the whole text and can shrink to its minimum width."""

    def __init__(
        self,
        text: str = "",
        mode: Qt.TextElideMode = Qt.TextElideMode.ElideRight,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._mode = mode
        self._full = text
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(20)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 - Qt naming
        self._full = text
        self._elide()
        self.updateGeometry()

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt override
        hint = super().sizeHint()
        margins = self.contentsMargins()
        width = self.fontMetrics().horizontalAdvance(self._full) + margins.left() + margins.right()
        return QSize(width + 2, hint.height())

    def minimumSizeHint(self) -> QSize:  # noqa: N802 - Qt override
        return QSize(self.minimumWidth(), super().minimumSizeHint().height())

    def full_text(self) -> str:
        return self._full

    def text(self) -> str:  # the whole name, also for callers and tests
        return self._full

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        metrics = self.fontMetrics()
        width = max(self.width(), 20)
        shown = metrics.elidedText(self._full, self._mode, width)
        if shown != self._full:
            shown = _tidy(shown)
        super().setText(shown)
        self.setToolTip(self._full if shown != self._full else "")


def _tidy(shown: str) -> str:
    """Drop dots and spaces right before or after the ellipsis Qt put in, so a
    text like "Loading... 3 / 9" never reads "Loading......" when cut."""
    head, mark, tail = shown.partition("\u2026")
    if not mark:
        return shown
    return head.rstrip(". ") + mark + tail.lstrip(". ")
