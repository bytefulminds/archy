"""The window's rounded corners and shadow on Windows, drawn by the system.

Archy's window on Windows is frameless (the toolbar is the title bar). It used
to be translucent, with rounded corners painted by Archy itself. But a window
with a native child window in it (a playing video, on Windows) can no longer be
translucent: the see-through corners then turned black, and stayed so. So the
window is opaque, and the Desktop Window Manager rounds it and gives it its
shadow and border, the way Windows 11 does for its own windows (Windows 10
keeps square corners, as its own windows have).

Done with ctypes on dwmapi.dll (no extra dependency). Every step is optional:
on any problem the window simply stays square.
"""

from __future__ import annotations

import ctypes
import sys

_DWMWA_WINDOW_CORNER_PREFERENCE = 33  # Windows 11
_DWMWCP_ROUND = 2


class _Margins(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_int),
        ("right", ctypes.c_int),
        ("top", ctypes.c_int),
        ("bottom", ctypes.c_int),
    ]


def round_and_shadow(hwnd: int) -> bool:
    """Let the system round the window and draw its shadow. True when the
    corner preference was accepted (Windows 11)."""
    if sys.platform != "win32" or not hwnd:
        return False
    try:
        dwm = ctypes.WinDLL("dwmapi")  # type: ignore[attr-defined]
    except OSError:
        return False
    handle = ctypes.c_void_p(hwnd)
    rounded = False
    try:
        preference = ctypes.c_int(_DWMWCP_ROUND)
        result = dwm.DwmSetWindowAttribute(
            handle,
            _DWMWA_WINDOW_CORNER_PREFERENCE,
            ctypes.byref(preference),
            ctypes.sizeof(preference),
        )
        rounded = result == 0
    except Exception:  # noqa: BLE001 - older Windows: square, that is all
        rounded = False
    try:
        # A frame of one pixel "into" the window is what makes the system draw
        # the drop shadow of a frameless window; Archy's own painting covers it.
        margins = _Margins(1, 1, 1, 1)
        dwm.DwmExtendFrameIntoClientArea(handle, ctypes.byref(margins))
    except Exception:  # noqa: BLE001, S110 - no shadow then
        pass
    return rounded
