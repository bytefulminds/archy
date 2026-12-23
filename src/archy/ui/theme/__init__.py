from __future__ import annotations

# The theme, split into small modules a junior can navigate:
#   * palette  - the colours of the light and dark appearance, set_mode and
#                set_accent
#   * icons    - the inline-SVG icon set and symbol_icon() (icons re-tint
#                themselves when the appearance changes)
#   * stylesheet - the QSS builder for all the chrome
#   * fonts    - the interface font (the system's) and the bundled mono font
#
# Callers keep using this package exactly as before: `from archy.ui import
# theme` then `theme.ACCENT`, `theme.symbol_icon(...)`, `theme.stylesheet()`,
# etc. Colour tokens are served live through __getattr__ (below) so that a
# runtime accent change via set_accent() is reflected everywhere on the next
# read - importing the names eagerly here would freeze them at their startup
# values and silently break live re-theming.
from archy.ui.theme import palette as _palette
from archy.ui.theme.fonts import load_fonts
from archy.ui.theme.icons import symbol_icon, symbol_pixmap, toggle_icon
from archy.ui.theme.palette import app_palette, dark_palette, ratio_color, set_accent, set_mode
from archy.ui.theme.stylesheet import stylesheet

__all__ = [
    "APPEARANCES",
    "app_palette",
    "apply",
    "dark_palette",
    "load_fonts",
    "ratio_color",
    "refresh_app",
    "resolve_mode",
    "set_accent",
    "set_appearance",
    "set_mode",
    "stylesheet",
    "symbol_icon",
    "symbol_pixmap",
    "toggle_icon",
    "watch_system",
]

# The appearance setting: follow the operating system, or always light or dark.
APPEARANCES = ("system", "light", "dark")


def __getattr__(name: str) -> object:
    """Serve colour tokens (ACCENT, TEXT_PRIMARY, ACCENT_RGB, MONO_FAMILY, ...)
    live from the palette module, so accent changes are always up to date."""
    try:
        return getattr(_palette, name)
    except AttributeError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None


def resolve_mode(appearance: str) -> str:
    """ "light" or "dark" for an appearance setting: the system's own choice for
    "system" (dark when the system does not say)."""
    if appearance in ("light", "dark"):
        return appearance
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication

    hints = QGuiApplication.styleHints() if QGuiApplication.instance() is not None else None
    scheme = getattr(hints, "colorScheme", None)
    if scheme is not None:
        value = scheme()
        if value == Qt.ColorScheme.Light:
            return "light"
        if value == Qt.ColorScheme.Dark:
            return "dark"
    return "dark"


def _tell_system(appearance: str) -> None:
    """Let native parts (title bars, file dialogs) follow the same appearance
    (Qt 6.8+): a fixed choice is passed on, "system" lets them follow the OS."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication

    if QGuiApplication.instance() is None:
        return
    hints = QGuiApplication.styleHints()
    setter = getattr(hints, "setColorScheme", None)
    if setter is None:
        return
    scheme = {"light": Qt.ColorScheme.Light, "dark": Qt.ColorScheme.Dark}.get(
        appearance, Qt.ColorScheme.Unknown
    )
    if hints.colorScheme() != scheme or appearance == "system":
        setter(scheme)


def apply(app: object, appearance: str = "system") -> None:
    """Fonts, the appearance, the palette and the stylesheet for the app."""
    from PySide6.QtWidgets import QApplication

    assert isinstance(app, QApplication)
    load_fonts()
    app.setFont(interface_font())
    app.setStyle("Fusion")  # consistent base across platforms for our palette
    # Menus without icons, as on macOS: some actions have one and most do not,
    # which made the menus uneven.
    from PySide6.QtCore import Qt

    app.setAttribute(Qt.ApplicationAttribute.AA_DontShowIconsInMenus, True)
    _tell_system(appearance)
    set_mode(resolve_mode(appearance))
    app.setPalette(app_palette())
    app.setStyleSheet(stylesheet())


def interface_font():  # noqa: ANN201 - QFont
    """The system's interface font at the size platform apps use (13 px)."""
    from PySide6.QtGui import QFont

    font = QFont(_palette.UI_FONT) if _palette.UI_FONT is not None else QFont()
    font.setPixelSize(13)
    return font


def set_appearance(appearance: str) -> bool:
    """Apply an appearance setting live. True when the colours changed (the
    caller then refreshes what paints its own colours)."""
    _tell_system(appearance)
    mode = resolve_mode(appearance)
    if mode == _palette.MODE:
        return False
    set_mode(mode)
    refresh_app()
    return True


def watch_system(slot) -> None:  # noqa: ANN001 - a bound method of a QObject
    """Connect ``slot`` to the operating system switching between light and
    dark (Qt 6.5+); the owner re-applies its appearance setting. A bound
    method of a QObject is disconnected by Qt when its owner goes away."""
    from PySide6.QtGui import QGuiApplication

    hints = QGuiApplication.styleHints()
    signal = getattr(hints, "colorSchemeChanged", None)
    if signal is not None:
        signal.connect(slot)


def refresh_app() -> None:
    """Re-apply the palette + stylesheet to the running app so an accent or
    appearance change takes effect live for all widgets already shown."""
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is not None:
        app.setPalette(app_palette())
        app.setStyleSheet(stylesheet())
