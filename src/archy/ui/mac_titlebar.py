"""The macOS title bar as one unified toolbar.

The main window's content reaches under the title bar
(``Qt.ExpandedClientAreaHint``), so Archy's toolbar is the title bar. A plain
title bar is 28 px high, which leaves the traffic lights at the top of the
52 px toolbar. An empty ``NSToolbar`` in the unified style makes the title bar
as high as the toolbar and centres the lights in it, as in Finder; the title
text is hidden and the bar transparent, so only Archy's own toolbar shows.

Done with the Objective-C runtime through ctypes (no extra dependency). Every
step is optional: on any problem the window simply keeps the plain title bar.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import sys
from ctypes import c_bool, c_char_p, c_long, c_ulong, c_void_p

_FULL_SIZE_CONTENT_VIEW = 1 << 15  # NSWindowStyleMaskFullSizeContentView
_TOOLBAR_STYLE_UNIFIED = 3  # NSWindowToolbarStyleUnified
_TITLE_HIDDEN = 1  # NSWindowTitleHidden
_SEPARATOR_NONE = 1  # NSTitlebarSeparatorStyleNone

_runtime = None


def _objc():  # noqa: ANN202 - ctypes.CDLL | None
    global _runtime
    if _runtime is None:
        objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
        ctypes.cdll.LoadLibrary(ctypes.util.find_library("AppKit"))
        objc.objc_getClass.restype = c_void_p
        objc.objc_getClass.argtypes = [c_char_p]
        objc.sel_registerName.restype = c_void_p
        objc.sel_registerName.argtypes = [c_char_p]
        _runtime = objc
    return _runtime


def _send(obj, selector: str, *args, restype=c_void_p, argtypes=()):  # noqa: ANN001, ANN002, ANN202
    """``[obj selector:args...]`` with an exact C signature (arm64 needs it)."""
    objc = _objc()
    address = ctypes.cast(objc.objc_msgSend, c_void_p).value
    function = ctypes.CFUNCTYPE(restype, c_void_p, c_void_p, *argtypes)(address)
    return function(obj, objc.sel_registerName(selector.encode()), *args)


def _responds(obj, selector: str) -> bool:  # noqa: ANN001
    selector_ptr = _objc().sel_registerName(selector.encode())
    return bool(
        _send(obj, "respondsToSelector:", selector_ptr, restype=c_bool, argtypes=(c_void_p,))
    )


def unify(view_id: int) -> bool:
    """Give the window of the NSView ``view_id`` (a widget's ``winId()``) the
    unified toolbar title bar. Safe to call again (after Qt made a new native
    window). Returns True when it was applied."""
    if sys.platform != "darwin" or not view_id:
        return False
    try:
        window = _send(c_void_p(view_id), "window")
        if not window:
            return False
        if _send(window, "toolbar"):
            return True  # done before for this window
        mask = _send(window, "styleMask", restype=c_ulong)
        _send(
            window,
            "setStyleMask:",
            mask | _FULL_SIZE_CONTENT_VIEW,
            restype=None,
            argtypes=(c_ulong,),
        )
        name = _send(
            _objc().objc_getClass(b"NSString"),
            "stringWithUTF8String:",
            b"archy.toolbar",
            argtypes=(c_char_p,),
        )
        toolbar = _send(
            _send(_objc().objc_getClass(b"NSToolbar"), "alloc"),
            "initWithIdentifier:",
            name,
            argtypes=(c_void_p,),
        )
        if not toolbar:
            return False
        _send(window, "setToolbar:", toolbar, restype=None, argtypes=(c_void_p,))
        _send(toolbar, "release", restype=None)  # the window keeps it
        if _responds(window, "setToolbarStyle:"):  # macOS 11 and later
            _send(
                window,
                "setToolbarStyle:",
                _TOOLBAR_STYLE_UNIFIED,
                restype=None,
                argtypes=(c_long,),
            )
        if _responds(window, "setTitlebarSeparatorStyle:"):
            _send(
                window,
                "setTitlebarSeparatorStyle:",
                _SEPARATOR_NONE,
                restype=None,
                argtypes=(c_long,),
            )
        _send(window, "setTitleVisibility:", _TITLE_HIDDEN, restype=None, argtypes=(c_long,))
        _send(window, "setTitlebarAppearsTransparent:", True, restype=None, argtypes=(c_bool,))
    except Exception:  # noqa: BLE001 - optional cosmetics, never fatal
        return False
    return True
