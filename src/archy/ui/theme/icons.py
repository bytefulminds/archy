from __future__ import annotations

from PySide6.QtCore import QByteArray, QRect, QSize, Qt
from PySide6.QtGui import QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from archy.ui.theme import palette

# The app's icon set: inline line-SVGs drawn to match the Soft Depth design, so
# every glyph is an exact vector (no icon font, no external files). Call
# symbol_icon("<name>", size, color) to get a tinted QIcon. Results are cached
# per (name, size, color).
#
# Each value below is the inner SVG of a 24x24 symbol; elements carry
# class="ico" (a 1.6px stroked line icon) or class="ico-fill" (a solid shape),
# which _TintEngine turns into the requested color when it paints.
_ICON_SVG: dict[str, str] = {
    "search": '<circle class="ico" cx="11" cy="11" r="6.5"/><path class="ico" d="M20 20l-4.3-4.3"/>',  # noqa: E501
    "folder": '<path class="ico" d="M4 6.5c0-.83.67-1.5 1.5-1.5H10l1.6 2h7.4c.83 0 1.5.67 1.5 1.5v8.5c0 1.1-.9 2-2 2H5.5c-.83 0-1.5-.67-1.5-1.5z"/>',  # noqa: E501
    "refresh": '<path class="ico" d="M4 12a8 8 0 0 1 13.6-5.7M20 12a8 8 0 0 1-13.6 5.7"/><path class="ico" d="M17 4v3.5h-3.5M7 20v-3.5h3.5"/>',  # noqa: E501
    "minus": '<path class="ico" d="M5 12h14"/>',
    "square": '<rect class="ico" x="6" y="6" width="12" height="12" rx="1.5"/>',
    "restore": '<rect class="ico" x="8" y="8" width="10" height="10" rx="1.5"/><path class="ico" d="M6 15V7a1.5 1.5 0 0 1 1.5-1.5H15"/>',  # noqa: E501
    "x": '<path class="ico" d="M6 6l12 12M18 6L6 18"/>',
    "grid": '<rect class="ico" x="4" y="4" width="6.5" height="6.5" rx="1.3"/><rect class="ico" x="13.5" y="4" width="6.5" height="6.5" rx="1.3"/><rect class="ico" x="4" y="13.5" width="6.5" height="6.5" rx="1.3"/><rect class="ico" x="13.5" y="13.5" width="6.5" height="6.5" rx="1.3"/>',  # noqa: E501
    "image": '<rect class="ico" x="3.5" y="4.5" width="17" height="15" rx="2"/><circle class="ico" cx="9" cy="10" r="1.6"/><path class="ico" d="M4 17l5-5 3.5 3.5L16 12l4 4.5"/>',  # noqa: E501
    "video": '<rect class="ico" x="3" y="6" width="13" height="12" rx="2"/><path class="ico" d="M16.5 10l4-2.4v8.8l-4-2.4z"/>',  # noqa: E501
    "doc": '<path class="ico" d="M7 3.5h7l4 4V19a1.5 1.5 0 0 1-1.5 1.5H7A1.5 1.5 0 0 1 5.5 19V5A1.5 1.5 0 0 1 7 3.5z"/><path class="ico" d="M14 3.5V8h4"/><path class="ico" d="M8.5 13h7M8.5 16h5"/>',  # noqa: E501
    "dots": '<circle class="ico-fill" cx="6" cy="12" r="1.5"/><circle class="ico-fill" cx="12" cy="12" r="1.5"/><circle class="ico-fill" cx="18" cy="12" r="1.5"/>',  # noqa: E501
    # "More actions" in the toolbar: the dots in a circle, like the Finder's
    # action button (the plain dots stand for "Other" in the sidebar).
    "dots_circle": '<circle class="ico" cx="12" cy="12" r="8.5"/><circle class="ico-fill" cx="8" cy="12" r="1.25"/><circle class="ico-fill" cx="12" cy="12" r="1.25"/><circle class="ico-fill" cx="16" cy="12" r="1.25"/>',  # noqa: E501
    "chev_right": '<path class="ico" d="M9 6l7 6-7 6"/>',
    "chev_left": '<path class="ico" d="M15 6l-7 6 7 6"/>',
    "chev_down": '<path class="ico" d="M6 9l6 6 6-6"/>',
    "list": '<path class="ico" d="M4 6.5h16M4 12h16M4 17.5h16"/>',
    "compact": '<path class="ico" d="M4 6.5h9M4 12h9M4 17.5h9"/><circle class="ico" cx="19" cy="6.5" r="1"/><circle class="ico" cx="19" cy="12" r="1"/><circle class="ico" cx="19" cy="17.5" r="1"/>',  # noqa: E501
    "thumb": '<rect class="ico" x="4" y="4" width="7" height="7" rx="1.3"/><rect class="ico" x="13" y="4" width="7" height="7" rx="1.3"/><rect class="ico" x="4" y="13" width="7" height="7" rx="1.3"/><rect class="ico" x="13" y="13" width="7" height="7" rx="1.3"/>',  # noqa: E501
    "thumb_lg": '<rect class="ico" x="3.5" y="3.5" width="8.5" height="8.5" rx="1.3"/><rect class="ico" x="12" y="3.5" width="8.5" height="8.5" rx="1.3"/><rect class="ico" x="3.5" y="12" width="8.5" height="8.5" rx="1.3"/><rect class="ico" x="12" y="12" width="8.5" height="8.5" rx="1.3"/>',  # noqa: E501
    "plus": '<path class="ico" d="M12 5v14M5 12h14"/>',
    "stop": '<rect class="ico-fill" x="6.5" y="6.5" width="11" height="11" rx="1.5"/>',
    "music": '<path class="ico" d="M9 17.5V6.2l10-2v11.3"/><circle class="ico" cx="6.5" cy="17.5" r="2.5"/><circle class="ico" cx="16.5" cy="15.5" r="2.5"/>',  # noqa: E501
    "sort": '<path class="ico" d="M4 7h16M7 12h10M10 17h4"/>',
    "locate": '<circle class="ico" cx="12" cy="12" r="6.5"/><circle cx="12" cy="12" r="2.2" fill="currentColor"/><path class="ico" d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3"/>',  # noqa: E501
    "warning": '<path class="ico" d="M12 4.2 20.6 19H3.4z"/><path class="ico" d="M12 10v4.4"/><circle cx="12" cy="16.9" r="1" fill="currentColor"/>',  # noqa: E501
    "info": '<circle class="ico" cx="12" cy="12" r="8.2"/><path class="ico" d="M12 11v5.2"/><circle cx="12" cy="8.3" r="1" fill="currentColor"/>',  # noqa: E501
    "rotate": '<path class="ico" d="M4.5 10.5A7.5 7.5 0 1 1 5 15"/><path class="ico" d="M4.5 5.5v5h5"/>',  # noqa: E501
    "zoom_out": '<circle class="ico" cx="11" cy="11" r="6.5"/><path class="ico" d="M20 20l-4.3-4.3"/><path class="ico" d="M8.2 11h5.6"/>',  # noqa: E501
    "zoom_in": '<circle class="ico" cx="11" cy="11" r="6.5"/><path class="ico" d="M20 20l-4.3-4.3"/><path class="ico" d="M11 8.2v5.6M8.2 11h5.6"/>',  # noqa: E501
    "fullscreen": '<path class="ico" d="M4 9V5h4M20 9V5h-4M4 15v4h4M20 15v4h-4"/>',
    "play": '<path class="ico-fill" d="M6.5 4.5v15l13-7.5z"/>',
    "pause": '<path class="ico-fill" d="M7 4.5h3v15H7zM14 4.5h3v15h-3z"/>',
    "back10": '<path class="ico" d="M6 6.5A8.5 8.5 0 1 1 4.4 13"/><path class="ico" d="M6 4v3.2H9.2"/>',  # noqa: E501
    "fwd10": '<path class="ico" d="M18 6.5A8.5 8.5 0 1 0 19.6 13"/><path class="ico" d="M18 4v3.2h-3.2"/>',  # noqa: E501
    "download": '<path class="ico" d="M12 3.5v11.5M8 11.5l4 4 4-4"/><path class="ico" d="M4.5 17v2.5A1.5 1.5 0 0 0 6 21h12a1.5 1.5 0 0 0 1.5-1.5V17"/>',  # noqa: E501
    "check": '<path class="ico" d="M5 12.5l4.5 4.5L19 7.5" style="stroke-width:2.2"/>',
    "folder_plus": '<path class="ico" d="M4 6.5c0-.83.67-1.5 1.5-1.5H10l1.6 2h7.4c.83 0 1.5.67 1.5 1.5v8.5c0 1.1-.9 2-2 2H5.5c-.83 0-1.5-.67-1.5-1.5z"/><path class="ico" d="M12 10.5v5M9.5 13h5"/>',  # noqa: E501
    "cog": '<circle class="ico" cx="12" cy="12" r="3"/><path class="ico" d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/>',  # noqa: E501
    "file_plus": '<path class="ico" d="M13 3.5H7A1.5 1.5 0 0 0 5.5 5v14A1.5 1.5 0 0 0 7 20.5h10A1.5 1.5 0 0 0 18.5 19V9L13 3.5z"/><path class="ico" d="M13 3.5V9h5.5"/><path class="ico" d="M11.5 12.5v4M9.5 14.5h4"/>',  # noqa: E501
    "lock": '<rect class="ico" x="5" y="10.5" width="14" height="10" rx="2"/><path class="ico" d="M8 10.5V7.5a4 4 0 0 1 8 0v3"/><circle cx="12" cy="15.5" r="1.4" fill="currentColor"/>',  # noqa: E501
    "lock_open": '<rect class="ico" x="5" y="10.5" width="14" height="10" rx="2"/><path class="ico" d="M8 10.5V7.5a4 4 0 0 1 7.7-1.6"/><circle cx="12" cy="15.5" r="1.4" fill="currentColor"/>',  # noqa: E501
    "sidebar": '<rect class="ico" x="3.5" y="5" width="17" height="14" rx="2"/><path class="ico" d="M9.5 5v14"/>',  # noqa: E501
    "inspector": '<rect class="ico" x="3.5" y="5" width="17" height="14" rx="2"/><path class="ico" d="M14.5 5v14"/>',  # noqa: E501
    "archive": '<rect class="ico" x="4" y="4" width="16" height="16" rx="2.5"/><path class="ico" d="M12 4v3M12 9v2M12 13v2"/><rect class="ico" x="10.5" y="15" width="3" height="3" rx=".8"/>',  # noqa: E501
    "eye": '<path class="ico" d="M2.5 12s3.5-6.5 9.5-6.5S21.5 12 21.5 12s-3.5 6.5-9.5 6.5S2.5 12 2.5 12z"/><circle class="ico" cx="12" cy="12" r="2.8"/>',  # noqa: E501
    "camera": '<path class="ico" d="M4 8.5A1.5 1.5 0 0 1 5.5 7H8l1.2-2h5.6L16 7h2.5A1.5 1.5 0 0 1 20 8.5V18a1.5 1.5 0 0 1-1.5 1.5h-13A1.5 1.5 0 0 1 4 18z"/><circle class="ico" cx="12" cy="13" r="3.3"/>',  # noqa: E501
}

# Friendly aliases: the semantic names the rest of the app asks for, mapped onto
# the drawing names above. This lets call sites say symbol_icon("folder_zip")
# or symbol_icon("rotate_right") without caring which base glyph is reused.
_ICON_ALIASES: dict[str, str] = {
    "folder_zip": "folder",
    "folder_open": "folder",
    "movie": "video",
    "picture_as_pdf": "doc",
    "description": "doc",
    "note_stack": "dots",
    "insert_drive_file": "doc",
    "audio_file": "doc",
    "settings": "cog",
    "sort": "list",
    "more_vert": "dots",
    "view_list": "list",
    "view_headline": "compact",
    "grid_view": "thumb_lg",
    "apps": "thumb",
    "rotate_left": "rotate",
    "rotate_right": "rotate",
    "chevron_left": "chev_left",
    "chevron_right": "chev_right",
    "chevron_down": "chev_down",
    "fullscreen_exit": "fullscreen",
    "unarchive": "download",
    "select_all": "check",
    "play_arrow": "play",
    "fast_forward": "fwd10",
    "fast_rewind": "back10",
    "close": "x",
    "remove": "minus",
    "crop_square": "square",
    "filter_none": "restore",
}
_icon_cache: dict[tuple[str, int, str], QIcon] = {}


def _token_for(color: str) -> str | None:
    """The theme token currently drawn in ``color``, if any: an icon in that
    colour follows the token when the appearance or accent changes."""
    wanted = color.upper()
    for name in palette.THEMABLE:
        value = getattr(palette, name, "")
        if isinstance(value, str) and value.upper() == wanted:
            return name
    return None


def _svg_document(inner: str, color: str) -> bytes:
    body = inner.replace('class="ico-fill"', f'fill="{color}" stroke="none"')
    body = body.replace(
        'class="ico"',
        f'fill="none" stroke="{color}" stroke-width="1.6" '
        'stroke-linecap="round" stroke-linejoin="round"',
    )
    body = body.replace("currentColor", color)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">{body}</svg>'.encode()


class _TintEngine(QIconEngine):
    """Draws a line icon in a colour that is looked up when it is painted, so
    one QIcon re-tints itself after a switch between light and dark (or a new
    accent). Each state (off/on) has a colour: a theme token name or a fixed
    hex. Rendered pixmaps are cached per colour and pixel size."""

    def __init__(self, inner: str, colors: dict[QIcon.State, str]) -> None:
        super().__init__()
        self._inner = inner
        self._colors = colors
        self._pixmaps: dict[tuple[str, int, int], QPixmap] = {}

    def _color(self, mode: QIcon.Mode, state: QIcon.State) -> str:
        if mode == QIcon.Mode.Disabled:
            return palette.TEXT_DISABLED
        spec = self._colors.get(state) or self._colors[QIcon.State.Off]
        value = getattr(palette, spec, None) if not spec.startswith("#") else spec
        return value if isinstance(value, str) and value else spec

    def _render(self, width: int, height: int, color: str) -> QPixmap:
        key = (color, width, height)
        cached = self._pixmaps.get(key)
        if cached is not None:
            return cached
        pixmap = QPixmap(max(1, width), max(1, height))
        pixmap.fill(Qt.GlobalColor.transparent)
        renderer = QSvgRenderer(QByteArray(_svg_document(self._inner, color)))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter)
        painter.end()
        if len(self._pixmaps) > 16:
            self._pixmaps.clear()
        self._pixmaps[key] = pixmap
        return pixmap

    def paint(self, painter: QPainter, rect: QRect, mode: QIcon.Mode, state: QIcon.State) -> None:
        ratio = painter.device().devicePixelRatioF() if painter.device() is not None else 1.0
        pixmap = self._render(
            round(rect.width() * ratio), round(rect.height() * ratio), self._color(mode, state)
        )
        painter.drawPixmap(rect, pixmap)

    def pixmap(self, size: QSize, mode: QIcon.Mode, state: QIcon.State) -> QPixmap:
        return QPixmap(self._render(size.width(), size.height(), self._color(mode, state)))

    def scaledPixmap(  # noqa: N802 - Qt override
        self, size: QSize, mode: QIcon.Mode, state: QIcon.State, scale: float
    ) -> QPixmap:
        pixmap = QPixmap(
            self._render(
                round(size.width() * scale), round(size.height() * scale), self._color(mode, state)
            )
        )
        pixmap.setDevicePixelRatio(scale)
        return pixmap

    def clone(self) -> QIconEngine:
        return _TintEngine(self._inner, dict(self._colors))


def _spec(color: str) -> str:
    """What an icon remembers of its colour: the token it matches now, or the
    fixed hex (a colour on an always-dark surface, such as the video bar)."""
    return _token_for(color) or color


def toggle_icon(name: str, size: int, off_color: str, on_color: str) -> QIcon:
    """An icon for a checkable button: ``off_color`` normally, ``on_color``
    while checked (so it stays visible on the accent fill)."""
    inner = _ICON_SVG.get(_ICON_ALIASES.get(name, name))
    if inner is None:
        return QIcon()
    return QIcon(
        _TintEngine(inner, {QIcon.State.Off: _spec(off_color), QIcon.State.On: _spec(on_color)})
    )


def symbol_icon(name: str, size: int = 18, color: str | None = None) -> QIcon:
    """A QIcon drawn from the inline line-SVG icon set, in a colour. A colour
    that is a theme token (TEXT_SECONDARY, ACCENT, ...) follows that token when
    the appearance changes."""
    key_name = _ICON_ALIASES.get(name, name)
    inner = _ICON_SVG.get(key_name)
    if inner is None:
        return QIcon()
    spec = _spec(color or palette.TEXT_SECONDARY)
    key = (key_name, size, spec)
    cached = _icon_cache.get(key)
    if cached is not None:
        return cached
    icon = QIcon(_TintEngine(inner, {QIcon.State.Off: spec}))
    _icon_cache[key] = icon
    return icon


def symbol_pixmap(name: str, size: int, color: str | None = None) -> QPixmap:
    """The icon as a picture for a QLabel, drawn straight from its SVG at the
    screen's pixel ratio (sharp on a Retina screen). Unlike symbol_icon it does
    not follow a later switch of appearance; IconLabel does."""
    from PySide6.QtGui import QGuiApplication

    inner = _ICON_SVG.get(_ICON_ALIASES.get(name, name))
    ratio = QGuiApplication.instance().devicePixelRatio() if QGuiApplication.instance() else 1.0
    side = max(1, round(size * ratio))
    pixmap = QPixmap(side, side)
    pixmap.fill(Qt.GlobalColor.transparent)
    if inner is not None:
        renderer = QSvgRenderer(QByteArray(_svg_document(inner, color or palette.TEXT_SECONDARY)))
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        renderer.render(painter)
        painter.end()
    pixmap.setDevicePixelRatio(ratio)
    return pixmap
