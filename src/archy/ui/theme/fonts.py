from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QFontDatabase

from archy.ui.theme import palette

# The interface uses the system font (SF Pro on macOS, Segoe UI on Windows, the
# desktop's font on Linux), like the platform's own apps. Only the mono font is
# bundled (OFL), for code, text previews and a few numbers; load_fonts()
# registers it and records the system family in palette.UI_FAMILY. Files live
# in resources/fonts/ next to the package.
_FONT_DIR = Path(__file__).resolve().parent.parent.parent / "resources" / "fonts"


_loaded = False


def load_fonts() -> None:
    global _loaded
    if _loaded:  # the splash screen loads them before theme.apply() does
        return
    _loaded = True
    path = _FONT_DIR / "JetBrainsMono.ttf"
    if path.exists():
        QFontDatabase.addApplicationFont(str(path))
    system = QFontDatabase.systemFont(QFontDatabase.SystemFont.GeneralFont)
    family = system.family()
    palette.UI_FONT = system
    palette.UI_FAMILY = family
    palette.DISPLAY_FAMILY = family
