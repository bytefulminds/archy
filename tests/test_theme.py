from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest

try:
    from PySide6.QtWidgets import QApplication
except Exception as _exc:  # noqa: BLE001 - missing Qt libs/display -> skip
    pytest.skip(f"PySide6 GUI not available: {_exc}", allow_module_level=True)

from archy.ui.theme import palette


def _app() -> QApplication:
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def _back_to_dark():  # noqa: ANN202
    yield
    palette.set_accent("#45C0CD", "#CD7E45")
    palette.set_mode("dark")


@pytest.mark.parametrize("mode", ["light", "dark"])
def test_text_reads_on_every_surface(mode: str) -> None:
    # WCAG AA: 4.5:1 for text, the secondary text included, on every surface
    # it is drawn on, and on the hover and selection fills.
    palette.set_mode(mode)
    surfaces = [palette.WIN, palette.SIDEBAR, palette.CONTENT, palette.INSPECTOR, palette.RAISED]
    surfaces += [palette.blend(palette.SEL_BOX, palette.SIDEBAR)]
    surfaces += [palette.blend(palette.HOVER, palette.CONTENT)]
    for surface in surfaces:
        assert palette.contrast(palette.TEXT_PRIMARY, surface) >= 7, surface
        assert palette.contrast(palette.TEXT_SECONDARY, surface) >= 4.5, surface
    assert palette.contrast(palette.ACCENT_ON, palette.ACCENT) >= 4.5
    assert palette.contrast(palette.ACCENT_TEXT, palette.CONTENT) >= 4.5
    assert palette.contrast(palette.ERROR, palette.RAISED) >= 4.5


@pytest.mark.parametrize("accent", ["#45C0CD", "#FFD400", "#7CFC00", "#1E3A8A"])
def test_any_accent_stays_readable_in_both_appearances(accent: str) -> None:
    palette.set_accent(accent)
    for mode in ("light", "dark"):
        palette.set_mode(mode)
        assert palette.contrast(palette.ACCENT_ON, palette.ACCENT) >= 4.5, (accent, mode)
        assert palette.contrast(palette.ACCENT_TEXT, palette.CONTENT) >= 4.5, (accent, mode)


def test_the_light_accent_is_the_same_teal_darker() -> None:
    palette.set_mode("light")
    r, g, b = palette._to_rgb(palette.ACCENT)
    assert g > r and b > r  # still teal
    assert palette.contrast("#FFFFFF", palette.ACCENT) >= 4.5


def test_icons_follow_the_appearance() -> None:
    # An icon made in a theme colour re-tints itself after a switch, so icons
    # built once (toolbar, sidebar) never need rebuilding.
    from archy.ui import theme

    _app()
    palette.set_mode("dark")
    icon = theme.symbol_icon("square", 24, palette.TEXT_SECONDARY)

    def drawn() -> set[str]:
        image = icon.pixmap(24, 24).toImage()
        return {
            image.pixelColor(x, y).name()
            for x in range(24)
            for y in range(24)
            if image.pixelColor(x, y).alpha() > 250
        }

    dark = drawn()
    palette.set_mode("light")
    light = drawn()
    assert dark and light and not dark & light
    assert palette.TEXT_SECONDARY.lower() in light
    # A fixed colour (for the always-dark video bar) stays as it is.
    fixed = theme.symbol_icon("square", 24, "#DFE7EC").pixmap(24, 24).toImage()
    assert "#dfe7ec" in {fixed.pixelColor(x, 12).name() for x in range(24)}


def test_the_appearance_setting_switches_the_window_live() -> None:
    from PySide6.QtGui import QPalette

    from archy.ui import theme
    from archy.ui.main_window import MainWindow

    app = _app()
    theme.apply(app)
    window = MainWindow()
    window.show()
    window._settings.set("theme/appearance", "light")
    window._apply_appearance()
    assert palette.MODE == "light"
    assert app.palette().color(QPalette.ColorRole.Window).name().upper() == palette.WIN
    assert palette.WIN in app.styleSheet()
    window._settings.set("theme/appearance", "dark")
    window._apply_appearance()
    assert palette.MODE == "dark"
    window._settings.set("theme/appearance", "system")
    window.close()
