from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QCheckBox, QComboBox, QFrame, QLabel, QSizePolicy

from archy.ui import theme

# Two Soft Depth form controls used by the settings screen:
#  - SoftComboBox: a QComboBox that always shows a chevron (so it reads as a
#    dropdown) and opens its list downward when there is room.
#  - SoftToggle: a slide switch (track + knob) with an unmistakable on/off state,
#    instead of a small tinted checkbox.


class SoftComboBox(QComboBox):
    """QComboBox with a visible chevron affordance and a downward-opening list."""

    def __init__(self, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMaxVisibleItems(8)

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        size = 14
        x = self.width() - size - 8
        y = (self.height() - size) // 2
        icon = theme.symbol_icon("chev_down", size, theme.TEXT_SECONDARY)
        icon.paint(painter, x, y, size, size)
        painter.end()

    def showPopup(self) -> None:  # noqa: N802 - Qt override
        super().showPopup()
        # Qt may drop the list upward when it thinks there is no room; force it
        # below the field whenever the screen actually has room, so it always
        # reads as a normal dropdown.
        container = self.findChild(QFrame)
        if container is None:
            return
        below = self.mapToGlobal(QPoint(0, self.height()))
        screen = self.screen().availableGeometry() if self.screen() else None
        if screen is not None and below.y() + container.height() <= screen.bottom():
            container.move(below.x(), below.y())


class SoftToggle(QCheckBox):
    """A checkable slide switch. Keeps the QCheckBox API (isChecked/setChecked/
    toggled), but paints a track + knob so the active state is clear at a glance,
    not only by color."""

    _TRACK_W = 42
    _TRACK_H = 22
    _KNOB = 16
    _GAP = 10  # space between switch and label text

    def __init__(self, text: str = "", parent=None) -> None:  # noqa: ANN001
        super().__init__(text, parent)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def sizeHint(self) -> QSize:  # noqa: N802 - Qt override
        fm = self.fontMetrics()
        text_w = fm.horizontalAdvance(self.text()) if self.text() else 0
        width = self._TRACK_W + (self._GAP + text_w if text_w else 0)
        return QSize(width, max(self._TRACK_H, fm.height()))

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        on = self.isChecked()
        enabled = self.isEnabled()
        track = QRectF(0, (self.height() - self._TRACK_H) / 2, self._TRACK_W, self._TRACK_H)

        if not enabled:
            # Clearly inactive: muted grey track/knob, but keep the knob position
            # so the stored on/off state is still legible.
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.SEP_SOLID))
            painter.drawRoundedRect(track, self._TRACK_H / 2, self._TRACK_H / 2)
        elif on:
            painter.setBrush(QColor(theme.ACCENT))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(track, self._TRACK_H / 2, self._TRACK_H / 2)
        else:
            painter.setBrush(QColor(theme.BORDER_STRONG))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawRoundedRect(track, self._TRACK_H / 2, self._TRACK_H / 2)

        # Knob
        margin = (self._TRACK_H - self._KNOB) / 2
        knob_x = track.right() - self._KNOB - margin if on else track.left() + margin
        knob = QRectF(knob_x, track.top() + margin, self._KNOB, self._KNOB)
        # A white knob with a faint shadow, as on macOS and Windows.
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 40))
        painter.drawEllipse(knob.translated(0, 0.6))
        painter.setBrush(QColor("#FFFFFF") if enabled else QColor(theme.TEXT_DISABLED))
        painter.drawEllipse(knob)

        # Label text to the right of the switch
        if self.text():
            color = QColor(theme.TEXT_PRIMARY if enabled else theme.TEXT_DISABLED)
            painter.setPen(color)
            text_rect = QRectF(
                self._TRACK_W + self._GAP,
                0,
                self.width() - self._TRACK_W - self._GAP,
                self.height(),
            )
            painter.drawText(
                text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, self.text()
            )
        painter.end()


class IconLabel(QLabel):
    """A label that shows a theme icon, drawn when it paints: it follows a
    switch between light and dark (a QLabel pixmap would keep the old tint)."""

    def __init__(self, name: str, size: int, color: str | None = None, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._size = size
        self.setFixedSize(size, size)
        self.set_icon(name, color)

    def set_icon(self, name: str, color: str | None = None) -> None:
        self._icon = theme.symbol_icon(name, self._size, color or theme.TEXT_SECONDARY)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        painter = QPainter(self)
        self._icon.paint(painter, self.rect())


class ElidedLabel(QLabel):
    """A label that shortens its text ("holi…2026.zip") when there is not
    room for all of it, with the whole text in the tooltip. It asks for the
    width of the whole text and can shrink to its minimum width."""

    def __init__(self, text: str = "", mode=Qt.TextElideMode.ElideMiddle) -> None:  # noqa: ANN001
        super().__init__()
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
        super().setText(shown)
        self.setToolTip(self._full if shown != self._full else "")
