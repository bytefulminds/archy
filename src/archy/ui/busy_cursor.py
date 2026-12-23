"""The wait cursor while the window does something for a moment.

Not on macOS: Qt draws its wait cursor there from a picture, and making that
picture (QImage::toCGImage for the cursor) crashed the app with a "trace
trap" when a text file was opened in the preview (Qt 6.11). Mac apps do not
set a wait cursor of their own anyway; the system shows its spinning cursor
when an app is busy for long. Elsewhere the usual override cursor.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication

_MAC = sys.platform == "darwin"


def start() -> None:
    if not _MAC:
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)


def stop() -> None:
    if not _MAC:
        QGuiApplication.restoreOverrideCursor()
