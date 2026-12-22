from __future__ import annotations

import sys

from PySide6.QtCore import QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath
from PySide6.QtWidgets import QListView, QStyle, QStyledItemDelegate

from archy.i18n import tr
from archy.services.formatting import format_size
from archy.services.preview import PreviewKind, kind_for_name
from archy.ui import theme
from archy.ui.archive_model import NODE_ROLE, category_of, icon_of

# The thumbnail tile, in the platform style (Finder, Photos, Explorer):
#  - a square box with the picture fitted in it (whole, not cropped), a 4px
#    corner and a faint shadow, or a large tinted icon for a folder or a file
#    without a picture;
#  - the name under it (centred, elided in the middle) and the size below that;
#  - selection on macOS: a grey box behind the picture and the name in an accent
#    pill; on Windows: a tinted tile with a thin accent border;
#  - a small dark badge bottom-left on a video (play) and a type badge on a
#    file whose kind is not obvious without a picture.

# Tiles grow with the width of the view, up to this factor of their base size
# (with one or two columns they would get very large, and blurry: thumbnails
# are decoded at 240 px).
MAX_GROW = 1.6

_WINDOWS = sys.platform == "win32"


def _badge_color(cat: str) -> str:
    return {"video": theme.WARNING, "document": theme.ERROR}.get(cat, theme.TEXT_SECONDARY)


_BADGE_CATS = ("video", "document", "other")


class GridDelegate(QStyledItemDelegate):
    def __init__(self, loader, parent=None, *, large: bool = False) -> None:  # noqa: ANN001
        super().__init__(parent)
        self._loader = loader
        self._large = large
        # In archive-search results, the secondary line shows the parent path
        # instead of the size, so a deep hit stays identifiable.
        self._search_mode = False
        self._compact = False
        self._spacing = 6
        self._apply_metrics()

    def _apply_metrics(self) -> None:
        # (tile width, tile height, icon size, label height): the picture is
        # square, the label holds the name and the size.
        label = 40
        base = (196, 196 + label, 72, label) if self._large else (136, 136 + label, 56, label)
        if self._compact:
            w, h, icon, label = base
            self._base = (int(w * 0.82), int(w * 0.82) + label, int(icon * 0.85), label)
        else:
            self._base = base
        self._width = getattr(self, "_width", 0)
        self._scale(self._fit_width(self._width))

    def _scale(self, cell_w: int) -> None:
        base_w, base_h, icon, label = self._base
        factor = cell_w / base_w
        self._cell_w = cell_w
        # The picture grows with the width; the name strip below stays as it is.
        self._cell_h = round((base_h - label) * factor) + label
        self._icon = round(icon * min(factor, 1.3))
        self._label_h = label

    def _fit_width(self, width: int) -> int:
        """The tile width for a view ``width`` px wide: as many columns as fit
        at the base size, sharing what is left over (up to MAX_GROW)."""
        base_w = self._base[0]
        spacing = self._spacing
        if width <= 0:
            return base_w
        room = width - spacing - 2  # Qt wraps a tile that would end exactly at the edge
        columns = max(1, room // (base_w + spacing))
        cell_w = room // columns - spacing
        return max(base_w, min(cell_w, int(base_w * MAX_GROW)))

    def fit(self, width: int, spacing: int) -> bool:
        """Size the tiles for a view ``width`` px wide; True when they changed."""
        self._width, self._spacing = width, spacing
        before = (self._cell_w, self._cell_h)
        self._scale(self._fit_width(width))
        return (self._cell_w, self._cell_h) != before

    def set_search_mode(self, on: bool) -> None:
        self._search_mode = on

    def set_compact(self, on: bool) -> None:
        if on != self._compact:
            self._compact = on
            self._apply_metrics()

    def sizeHint(self, option, index) -> QSize:  # noqa: ANN001, N802
        return QSize(self._cell_w, self._cell_h)

    def paint(self, painter, option, index) -> None:  # noqa: ANN001, N802
        node = index.data(NODE_ROLE)
        if node is None:
            super().paint(painter, option, index)
            return
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(option.rect).adjusted(3, 3, -3, -3)
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        hovered = bool(option.state & QStyle.StateFlag.State_MouseOver)
        box = QRectF(rect.left(), rect.top(), rect.width(), rect.height() - self._label_h)
        if _WINDOWS and (selected or hovered):
            # Explorer: the whole tile is tinted, with a thin accent border.
            painter.setPen(
                QColor(theme.ACCENT) if selected else Qt.PenStyle.NoPen  # type: ignore[arg-type]
            )
            painter.setBrush(_qcolor(theme.ACCENT_TINT if selected else theme.HOVER))
            painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), 4, 4)
        elif selected or hovered:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(_qcolor(theme.SEL_BOX if selected else theme.HOVER))
            painter.drawRoundedRect(box, 8, 8)

        cat = category_of(node)
        pixmap = self._loader.thumbnail(node.entry) if node.entry is not None else None
        has_picture = pixmap is not None and not pixmap.isNull()
        inner = box.adjusted(8, 8, -8, -8)
        if has_picture:
            picture = self._draw_picture(painter, pixmap, inner)
            if cat == "video":
                self._draw_badge(painter, picture, "play", "#FFFFFF")
        else:
            # Brighter for a file Archy can preview (music, a video without a
            # frame yet), dim for a type it cannot show.
            previewable = node.is_dir or kind_for_name(node.name) is not PreviewKind.UNSUPPORTED
            color = (
                theme.ACCENT_TEXT
                if node.is_dir
                else (theme.TEXT_SECONDARY if previewable else theme.TEXT_DISABLED)
            )
            size = round(self._icon * (1.5 if node.is_dir else 1.0))
            icon = theme.symbol_icon(icon_of(node), size, color)
            c = inner.center()
            icon.paint(painter, QRect(int(c.x() - size / 2), int(c.y() - size / 2), size, size))
            if cat in _BADGE_CATS and not node.is_dir:
                self._draw_badge(painter, inner, icon_of(node), _badge_color(cat))

        self._draw_label(painter, node, rect, selected)
        painter.restore()

    # ---------------------------------------------------------------- helpers
    def _draw_picture(self, painter, pixmap, rect: QRectF) -> QRectF:  # noqa: ANN001
        """The whole picture, fitted and centred in ``rect``, with a soft
        shadow; returns where it was drawn."""
        size = pixmap.size()
        ratio = pixmap.devicePixelRatio() or 1.0
        w, h = size.width() / ratio, size.height() / ratio
        if w <= 0 or h <= 0:
            return rect
        scale = min(rect.width() / w, rect.height() / h)
        dw, dh = w * scale, h * scale
        target = QRectF(rect.center().x() - dw / 2, rect.center().y() - dh / 2, dw, dh)
        painter.setPen(Qt.PenStyle.NoPen)
        for grow, alpha in ((1.5, 18), (0.5, 34)):
            painter.setBrush(QColor(0, 0, 0, alpha))
            painter.drawRoundedRect(target.adjusted(-grow, -grow + 1, grow, grow + 1), 5, 5)
        clip = QPainterPath()
        clip.addRoundedRect(target, 4, 4)
        painter.save()
        painter.setClipPath(clip)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(target, pixmap, QRectF(pixmap.rect()))
        painter.restore()
        return target

    def _draw_badge(self, painter, rect: QRectF, icon_name: str, color: str) -> None:  # noqa: ANN001
        size = 18
        x = int(rect.left()) + 5
        y = int(rect.bottom()) - size - 5
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 150))
        painter.drawRoundedRect(QRect(x, y, size, size), 4, 4)
        theme.symbol_icon(icon_name, 11, color).paint(painter, QRect(x + 4, y + 4, 10, 10))

    def _draw_label(self, painter, node, rect: QRectF, selected: bool) -> None:  # noqa: ANN001
        width = int(rect.width()) - 8
        top = int(rect.bottom() - self._label_h + 4)
        font = painter.font()
        font.setPixelSize(12)
        painter.setFont(font)
        fm = painter.fontMetrics()
        name = fm.elidedText(node.name, Qt.TextElideMode.ElideMiddle, width - 12)
        text_w = fm.horizontalAdvance(name)
        line = QRect(int(rect.center().x() - text_w / 2) - 6, top, text_w + 12, fm.height() + 2)
        if selected and not _WINDOWS:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(theme.ACCENT))
            painter.drawRoundedRect(QRectF(line), 4, 4)
            painter.setPen(QColor(theme.ACCENT_ON))
        else:
            painter.setPen(QColor(theme.TEXT_PRIMARY))
        painter.drawText(line, Qt.AlignmentFlag.AlignCenter, name)
        subtitle = self._subtitle(node)
        if subtitle is not None:
            small = painter.font()
            small.setPixelSize(11)
            painter.setFont(small)
            painter.setPen(QColor(theme.TEXT_SECONDARY))
            sub = painter.fontMetrics().elidedText(subtitle, Qt.TextElideMode.ElideLeft, width)
            painter.drawText(
                QRect(int(rect.left()) + 4, line.bottom() + 1, width, 15),
                Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
                sub,
            )

    def _subtitle(self, node) -> str | None:  # noqa: ANN001
        if self._search_mode:
            parent = node.path.rstrip("/").rsplit("/", 1)[0] if "/" in node.path.rstrip("/") else ""
            return f"/{parent}" if parent else tr("grid.root")
        if not node.is_dir:
            return format_size(node.size)
        return tr("count.items", count=len(node.children))


def _qcolor(token: str) -> QColor:
    """A QColor from a hex or an ``rgba(r, g, b, a)`` token."""
    if token.startswith("rgba"):
        parts = [p.strip() for p in token[token.index("(") + 1 : token.rindex(")")].split(",")]
        r, g, b = (int(float(v)) for v in parts[:3])
        return QColor(r, g, b, round(float(parts[3]) * 255))
    return QColor(token)


class TileGridView(QListView):
    """The thumbnail views: a wrapping icon grid whose tiles grow with the
    width, so the row is filled instead of leaving an empty band at the right
    until the next column fits."""

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        super().resizeEvent(event)
        self.fit_tiles()

    def fit_tiles(self) -> None:
        delegate = self.itemDelegate()
        if not isinstance(delegate, GridDelegate):
            return
        # Measured as if the scroll bar were there, so it appearing or going
        # away (more or fewer rows) does not change the tiles and reflow again.
        scroll = self.verticalScrollBar()
        reserve = 0 if scroll.isVisible() else scroll.sizeHint().width()
        width = self.viewport().width() - reserve
        if delegate.fit(width, self.spacing()):
            self.scheduleDelayedItemsLayout()
            self.viewport().update()
