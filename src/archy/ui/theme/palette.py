from __future__ import annotations

from PySide6.QtGui import QColor, QPalette

# The colour vocabulary of the theme, for a light and a dark appearance, plus
# the runtime-accent logic.
#
# Everything here is plain data and pure functions - no widgets. The tokens are
# module globals that set_mode() and set_accent() reassign; the stylesheet
# (stylesheet.py), the QPalette (app_palette below), the icon engine (icons.py)
# and the painters read them live, so a change re-themes the whole app.
#
# Two layers of names:
#   * the semantic tokens of the platform-style design (WIN, SIDEBAR, CONTENT,
#     INSPECTOR, WELL, RAISED, HOVER, SEP, SEL_BOX, ...): use these in new code;
#   * the older Soft Depth names (BASE, SURFACE, ELEVATED, OVERLAY, BORDER,
#     _GLASS, _EDGE, ...), kept as aliases of the semantic tokens so existing
#     code keeps working in both appearances.

# --------------------------------------------------------- the two appearances
_MODES: dict[str, dict[str, object]] = {
    "dark": {
        "WIN": "#1B1E22",
        "SIDEBAR": "#17191C",
        "CONTENT": "#1F2226",
        "CONTENT_ALT": "#232629",
        "INSPECTOR": "#1B1E22",
        "WELL": "#141619",
        "RAISED": "#2B2F34",
        "RAISED_HOVER": "#33383E",
        "PRESSED": "#23272B",
        "POPUP": "#2B2F34",
        "HOVER": "rgba(255, 255, 255, 0.06)",
        "HOVER_STRONG": "rgba(255, 255, 255, 0.10)",
        "SEP": "rgba(255, 255, 255, 0.08)",
        "BTN_BORDER": "rgba(255, 255, 255, 0.07)",
        "SEL_BOX": "rgba(255, 255, 255, 0.09)",
        "SEP_SOLID": "#2E3236",
        "BORDER_STRONG": "#3E444A",
        "SCROLL_HOVER": "#555C63",
        "TEXT_PRIMARY": "#E9EDF0",
        "TEXT_SECONDARY": "#9EA8B0",
        "TEXT_DISABLED": "#6B747C",
        "SUCCESS": "#5CC387",
        "WARNING": "#E9B25A",
        "ERROR": "#EF7D7D",
        "SCRIM": "rgba(10, 12, 14, 0.55)",
        "SCRIM_SOFT": "rgba(10, 12, 14, 0.42)",
        "MEDIA_BG": "#141619",
    },
    "light": {
        "WIN": "#ECEEF1",
        "SIDEBAR": "#E6E9EC",
        "CONTENT": "#FFFFFF",
        "CONTENT_ALT": "#F6F7F9",
        "INSPECTOR": "#F6F7F9",
        "WELL": "#ECEEF1",
        "RAISED": "#FFFFFF",
        "RAISED_HOVER": "#F4F5F7",
        "PRESSED": "#E6E8EB",
        "POPUP": "#FFFFFF",
        "HOVER": "rgba(0, 0, 0, 0.05)",
        "HOVER_STRONG": "rgba(0, 0, 0, 0.08)",
        "SEP": "rgba(0, 0, 0, 0.10)",
        "BTN_BORDER": "rgba(0, 0, 0, 0.14)",
        "SEL_BOX": "rgba(0, 0, 0, 0.07)",
        "SEP_SOLID": "#D9DDE1",
        "BORDER_STRONG": "#C3C9CF",
        "SCROLL_HOVER": "#A9B0B7",
        "TEXT_PRIMARY": "#1B2126",
        "TEXT_SECONDARY": "#525C66",
        "TEXT_DISABLED": "#8D969E",
        "SUCCESS": "#1F8A4C",
        "WARNING": "#9A6200",
        "ERROR": "#C43D3D",
        "SCRIM": "rgba(20, 22, 25, 0.62)",
        "SCRIM_SOFT": "rgba(20, 22, 25, 0.48)",
        "MEDIA_BG": "#E4E7EA",
    },
}

# The tokens a picture is drawn in (icons, tinted glyphs) may follow: an icon
# made in one of these colours re-tints itself when the appearance changes
# (see icons.py). Order matters only when two tokens share a colour.
THEMABLE = (
    "TEXT_PRIMARY",
    "TEXT_SECONDARY",
    "TEXT_DISABLED",
    "ACCENT",
    "ACCENT_ON",
    "ACCENT_TEXT",
    "SECONDARY",
    "SECONDARY_ON",
    "SUCCESS",
    "WARNING",
    "ERROR",
)

MODE = "dark"

# Filled in by set_mode() below (declared here for readers and type checkers).
WIN = SIDEBAR = CONTENT = CONTENT_ALT = INSPECTOR = WELL = ""
RAISED = RAISED_HOVER = PRESSED = POPUP = ""
HOVER = HOVER_STRONG = SEP = BTN_BORDER = SEL_BOX = ""
SEP_SOLID = BORDER_STRONG = SCROLL_HOVER = ""
TEXT_PRIMARY = TEXT_SECONDARY = TEXT_DISABLED = ""
SUCCESS = WARNING = ERROR = ""
SCRIM = SCRIM_SOFT = MEDIA_BG = ""

# Older names (aliases, see set_mode).
BASE = SURFACE = SURFACE_ALT = ELEVATED = OVERLAY = BORDER = DIVIDER = ""
_WIN_TOP = _WIN_MID = _WIN_BOTTOM = ""
_GLASS = _GLASS_SOFT = _GLASS_STRONG = _GLASS_TOP = ""
_EDGE = _EDGE_SOFT = _EDGE_STRONG = _HILITE = ""
_SCRIM = _SCRIM_SOFT = ""
_WINDOW_RADIUS = 12

# Accent pair: what the user chose (settings) and what is shown in the current
# appearance. ACCENT is the main interactive accent (selection, primary button,
# focus); SECONDARY is the complementary accent (brand details, badges).
_USER_ACCENT = "#45C0CD"
_USER_SECONDARY = "#CD7E45"
ACCENT = ACCENT_HOVER = ACCENT_PRESSED = ACCENT_ON = ACCENT_TEXT = ""
ACCENT_TINT = SELECTION_BG = _ACCENT_FILL = _ACCENT_FILL_HOVER = ""
SECONDARY = SECONDARY_HOVER = SECONDARY_PRESSED = SECONDARY_ON = SECONDARY_TEXT = ""
ACCENT_RGB: tuple[int, int, int] = (69, 192, 205)

# 5-step scale for the compression Ratio column (0% -> 100% compressed).
_RATIO_SCALE = (
    (0.20, "#8C96A3"),
    (0.45, "#B7C08C"),
    (0.70, "#8FC79A"),
    (0.90, "#5FC2A0"),
    (1.01, "#45C0CD"),
)

# The system font is the interface font (set by theme.apply from
# QFontDatabase); the bundled JetBrains Mono stays for code and text previews.
UI_FAMILY = ""
# The system font itself (a QFont from the platform, see fonts.load_fonts).
# Fonts are made from it rather than from its family name: on macOS that
# name (".AppleSystemUIFont") is not meant to be asked for by name.
UI_FONT = None
MONO_FAMILY = "JetBrains Mono"
DISPLAY_FAMILY = ""  # older name: titles now use the interface font


# --------------------------------------------------------- colour helpers
def _to_rgb(hexstr: str) -> tuple[int, int, int]:
    h = hexstr.lstrip("#")
    if len(h) >= 6:
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return 69, 192, 205


def _to_hex(rgb: tuple[float, float, float]) -> str:
    r, g, b = (max(0, min(255, int(round(c)))) for c in rgb)
    return f"#{r:02X}{g:02X}{b:02X}"


def _mix(a: str, b: str, t: float) -> str:
    """Mix hex ``a`` toward hex ``b`` by fraction ``t`` (0..1)."""
    ar, ag, ab = _to_rgb(a)
    br, bg, bb = _to_rgb(b)
    return _to_hex((ar + (br - ar) * t, ag + (bg - ag) * t, ab + (bb - ab) * t))


def _lighten(hexstr: str, t: float) -> str:
    return _mix(hexstr, "#FFFFFF", t)


def _darken(hexstr: str, t: float) -> str:
    return _mix(hexstr, "#000000", t)


def _luminance(hexstr: str) -> float:
    r, g, b = _to_rgb(hexstr)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def relative_luminance(hexstr: str) -> float:
    """WCAG relative luminance of a hex colour."""

    def lin(c: int) -> float:
        v = c / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = _to_rgb(hexstr)
    return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b)


def contrast(a: str, b: str) -> float:
    """WCAG contrast ratio between two hex colours (1 to 21)."""
    la, lb = sorted((relative_luminance(a), relative_luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def blend(rgba: str, background: str) -> str:
    """The solid colour an ``rgba(r, g, b, a)`` token shows over ``background``
    (a hex colour is returned as it is)."""
    if not rgba.startswith("rgba"):
        return rgba
    parts = rgba[rgba.index("(") + 1 : rgba.rindex(")")].split(",")
    r, g, b = (float(p) for p in parts[:3])
    a = float(parts[3])
    br, bg, bb = _to_rgb(background)
    return _to_hex((r * a + br * (1 - a), g * a + bg * (1 - a), b * a + bb * (1 - a)))


def _readable_on(hexstr: str, background: str, ratio: float) -> str:
    """``hexstr`` darkened (light background) or lightened (dark background)
    just enough to reach ``ratio`` against ``background``: the same hue, legible."""
    color = hexstr
    toward = _darken if relative_luminance(background) > 0.4 else _lighten
    step = 0.0
    while contrast(color, background) < ratio and step < 1.0:
        step += 0.04
        color = toward(hexstr, step)
    return color


def _on_color(hexstr: str) -> str:
    """Text/icon colour on top of a fill of ``hexstr``: white or a deep tint of
    the same hue, whichever reads better."""
    deep = _darken(hexstr, 0.90)
    return "#FFFFFF" if contrast("#FFFFFF", hexstr) >= contrast(deep, hexstr) else deep


def _rgba(hexstr: str, alpha: float) -> str:
    r, g, b = _to_rgb(hexstr)
    return f"rgba({r}, {g}, {b}, {alpha})"


# --------------------------------------------------------- mode and accent
def set_mode(mode: str) -> None:
    """Switch the tokens to the "light" or "dark" appearance (and recompute the
    accent for it). Call refresh_app() after a live change."""
    global MODE
    MODE = mode if mode in _MODES else "dark"
    g = globals()
    g.update(_MODES[MODE])
    dark = MODE == "dark"
    g.update(
        BASE=WIN,
        SURFACE=CONTENT,
        SURFACE_ALT=CONTENT_ALT,
        ELEVATED=RAISED,
        OVERLAY=POPUP,
        BORDER=SEP_SOLID,
        DIVIDER=SEP_SOLID,
        _WIN_TOP=WIN,
        _WIN_MID=WIN,
        _WIN_BOTTOM=WIN,
        _GLASS=HOVER,
        _GLASS_SOFT=HOVER,
        _GLASS_STRONG=HOVER_STRONG,
        _GLASS_TOP=HOVER_STRONG,
        _EDGE=SEP,
        _EDGE_SOFT=SEP,
        _EDGE_STRONG=BTN_BORDER if not dark else "rgba(255, 255, 255, 0.14)",
        _HILITE=HOVER_STRONG,
        _SCRIM=SCRIM,
        _SCRIM_SOFT=SCRIM_SOFT,
    )
    _apply_accent()
    # The first lines of a text file in a thumbnail are drawn like the text
    # preview: on a light or a dark editor.
    from archy.services import doc_thumbs

    doc_thumbs.set_dark(dark)


def set_accent(primary: str | None = None, secondary: str | None = None) -> None:
    """Remember the chosen primary/secondary accent and compute the shown
    shades for the current appearance. Call before building widgets (startup)
    and again on a live change, followed by refresh_app()."""
    global _USER_ACCENT, _USER_SECONDARY
    if primary:
        _USER_ACCENT = primary.upper()
    if secondary:
        _USER_SECONDARY = secondary.upper()
    _apply_accent()


def _apply_accent() -> None:
    global ACCENT, ACCENT_HOVER, ACCENT_PRESSED, ACCENT_ON, ACCENT_TEXT, ACCENT_TINT
    global SELECTION_BG, ACCENT_RGB, _ACCENT_FILL, _ACCENT_FILL_HOVER
    global SECONDARY, SECONDARY_HOVER, SECONDARY_PRESSED, SECONDARY_ON, SECONDARY_TEXT
    light = MODE == "light"
    # In the light appearance the same hue is darkened until white text on it
    # reads (4.5:1); in the dark one the chosen colour is shown as it is.
    ACCENT = _readable_on(_USER_ACCENT, "#FFFFFF", 4.5) if light else _USER_ACCENT
    ACCENT_HOVER = _lighten(ACCENT, 0.12) if light else _lighten(ACCENT, 0.18)
    ACCENT_PRESSED = _darken(ACCENT, 0.18)
    ACCENT_ON = _on_color(ACCENT)
    ACCENT_TEXT = _readable_on(_USER_ACCENT, CONTENT, 4.5)
    ACCENT_TINT = _rgba(ACCENT, 0.13 if light else 0.18)
    SELECTION_BG = _mix(ACCENT, CONTENT, 0.86 if light else 0.80)
    ACCENT_RGB = _to_rgb(ACCENT)
    _ACCENT_FILL = _rgba(ACCENT, 0.13 if light else 0.14)
    _ACCENT_FILL_HOVER = _rgba(ACCENT, 0.07 if light else 0.08)
    SECONDARY = _readable_on(_USER_SECONDARY, "#FFFFFF", 3.0) if light else _USER_SECONDARY
    SECONDARY_HOVER = _lighten(SECONDARY, 0.18)
    SECONDARY_PRESSED = _darken(SECONDARY, 0.22)
    SECONDARY_ON = _on_color(SECONDARY)
    SECONDARY_TEXT = _readable_on(_USER_SECONDARY, CONTENT, 4.5)


def ratio_color(ratio: float) -> QColor:
    """Color for a compression ratio in [0, 1] using the 5-step scale."""
    for threshold, hexcolor in _RATIO_SCALE:
        if ratio < threshold:
            return QColor(_readable_on(hexcolor, CONTENT, 3.0))
    return QColor(_readable_on(_RATIO_SCALE[-1][1], CONTENT, 3.0))


def app_palette() -> QPalette:
    """The app-wide QPalette for the current appearance, so item views and
    native controls render in it at native speed."""
    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, QColor(WIN))
    p.setColor(QPalette.ColorRole.WindowText, QColor(TEXT_PRIMARY))
    p.setColor(QPalette.ColorRole.Base, QColor(CONTENT))
    p.setColor(QPalette.ColorRole.AlternateBase, QColor(CONTENT_ALT))
    p.setColor(QPalette.ColorRole.Text, QColor(TEXT_PRIMARY))
    p.setColor(QPalette.ColorRole.ToolTipBase, QColor(POPUP))
    p.setColor(QPalette.ColorRole.ToolTipText, QColor(TEXT_PRIMARY))
    p.setColor(QPalette.ColorRole.Button, QColor(RAISED))
    p.setColor(QPalette.ColorRole.ButtonText, QColor(TEXT_PRIMARY))
    p.setColor(QPalette.ColorRole.BrightText, QColor("#FFFFFF"))
    p.setColor(QPalette.ColorRole.Highlight, QColor(SELECTION_BG))
    p.setColor(QPalette.ColorRole.HighlightedText, QColor(TEXT_PRIMARY))
    p.setColor(QPalette.ColorRole.PlaceholderText, QColor(TEXT_SECONDARY))
    p.setColor(QPalette.ColorRole.Link, QColor(ACCENT_TEXT))
    p.setColor(QPalette.ColorRole.Mid, QColor(SEP_SOLID))
    p.setColor(QPalette.ColorRole.Light, QColor(RAISED))
    p.setColor(QPalette.ColorRole.Dark, QColor(WELL))

    disabled = QPalette.ColorGroup.Disabled
    p.setColor(disabled, QPalette.ColorRole.Text, QColor(TEXT_DISABLED))
    p.setColor(disabled, QPalette.ColorRole.WindowText, QColor(TEXT_DISABLED))
    p.setColor(disabled, QPalette.ColorRole.ButtonText, QColor(TEXT_DISABLED))
    return p


dark_palette = app_palette  # older name


set_mode("dark")
