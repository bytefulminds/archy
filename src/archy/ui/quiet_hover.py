from __future__ import annotations

from PySide6.QtCore import QObject, QTimer
from PySide6.QtWidgets import QAbstractItemView, QStyle, QStyledItemDelegate

# While a list or the tiles scroll, the hover highlight would flash over every
# row or tile that passes under the pointer. Like the Finder, the views show no
# hover while they scroll; a moment after the scrolling stops, the item under
# the pointer lights up again.

_SETTLE_MS = 180


class QuietHover(QObject):
    """Tracks whether ``view`` is scrolling (its scroll bars move)."""

    def __init__(self, view: QAbstractItemView) -> None:
        super().__init__(view)
        self._view = view
        self.scrolling = False
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(_SETTLE_MS)
        self._timer.timeout.connect(self._settled)
        view.verticalScrollBar().valueChanged.connect(self._moved)
        view.horizontalScrollBar().valueChanged.connect(self._moved)
        view.setProperty("quietHover", True)
        view._quiet_hover = self  # type: ignore[attr-defined]

    def _moved(self, _value: int) -> None:
        self.scrolling = True
        self._timer.start()

    def _settled(self) -> None:
        self.scrolling = False
        self._view.viewport().update()


def scrolling(view: object) -> bool:
    """Whether ``view`` (an item view with a QuietHover) is scrolling now."""
    quiet = getattr(view, "_quiet_hover", None)
    return bool(quiet is not None and quiet.scrolling)


class QuietHoverDelegate(QStyledItemDelegate):
    """The plain item delegate, without the hover state while its view scrolls."""

    def initStyleOption(self, option, index) -> None:  # noqa: ANN001, N802 - Qt override
        super().initStyleOption(option, index)
        if scrolling(self.parent()):
            option.state &= ~QStyle.StateFlag.State_MouseOver


def quiet_hover(view: QAbstractItemView, *, delegate: bool = True) -> QuietHover:
    """Give ``view`` a quiet hover while it scrolls. With ``delegate`` the view
    gets a QuietHoverDelegate (for views on the default delegate); a view with
    its own delegate checks :func:`scrolling` itself."""
    quiet = QuietHover(view)
    if delegate:
        view.setItemDelegate(QuietHoverDelegate(view))
    return quiet
