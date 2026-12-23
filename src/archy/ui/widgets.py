from __future__ import annotations

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QCheckBox, QComboBox, QFrame, QLabel, QToolButton

from archy.ui import theme
from archy.ui.elided_label import ElidedLabel  # noqa: F401 - shared here too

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


class ProgressRing(QToolButton):
    """A small ring that fills as work goes on (an extraction), for the
    toolbar; with no amount known yet it turns as a busy ring. ``done``
    shows a check mark. A click is the caller's (the details)."""

    def __init__(self, parent=None) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setObjectName("progressRing")
        self.setFixedSize(30, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._value: float | None = None  # 0..1, None: busy
        self._done = False
        self._angle = 0
        self._spin = QTimer(self)
        self._spin.setInterval(40)
        self._spin.timeout.connect(self._turn)

    def set_value(self, value: float | None) -> None:
        self._done = False
        self._value = None if value is None else max(0.0, min(1.0, value))
        if self._value is None:
            if not self._spin.isActive():
                self._spin.start()
        else:
            self._spin.stop()
        self.update()

    def set_done(self) -> None:
        self._done = True
        self._value = 1.0
        self._spin.stop()
        self.update()

    def _turn(self) -> None:
        self._angle = (self._angle + 12) % 360
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: ANN001, N802 - Qt override
        from PySide6.QtGui import QPen

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        if self.underMouse():
            painter.setPen(Qt.PenStyle.NoPen)
            hover = QColor(theme.TEXT_PRIMARY)
            hover.setAlpha(24)
            painter.setBrush(hover)
            painter.drawRoundedRect(QRectF(self.rect()), 6, 6)
        side = 16.0
        box = QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side)
        track = QPen(QColor(theme.BORDER_STRONG), 2.2)
        painter.setPen(track)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(box)
        accent = QPen(QColor(theme.ACCENT_TEXT), 2.2)
        accent.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(accent)
        if self._done:
            painter.drawEllipse(box)
            check = box.adjusted(4, 4, -4, -4)
            painter.drawPolyline(
                [
                    QPoint(round(check.left()), round(check.center().y())),
                    QPoint(round(check.center().x() - 1), round(check.bottom() - 1)),
                    QPoint(round(check.right()), round(check.top() + 1)),
                ]
            )
        elif self._value is None:
            painter.drawArc(box, (90 - self._angle) * 16, -100 * 16)
        else:
            painter.drawArc(box, 90 * 16, -round(self._value * 360 * 16))
        painter.end()
