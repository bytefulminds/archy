from __future__ import annotations

import sys

from PySide6.QtCore import (
    QEvent,
    Qt,
    QTimer,
)
from PySide6.QtWidgets import (
    QWidget,
)

from archy.i18n import tr
from archy.ui import mac_titlebar, soft_dialog, theme, win_frame
from archy.ui.main_window.chrome import (
    ResizeGrip as _ResizeGrip,
)
from archy.ui.main_window.header import MAC

WINDOWS = sys.platform == "win32"


class WindowFrameMixin:
    """Frameless-window chrome: resize grips, responsive layout, resize/close.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    # ------------------------------------------------------------ window chrome
    def _build_resize_grips(self, host: QWidget) -> None:
        if MAC:
            return  # a real macOS window: the system resizes it
        edges = (
            Qt.Edge.TopEdge,
            Qt.Edge.BottomEdge,
            Qt.Edge.LeftEdge,
            Qt.Edge.RightEdge,
            Qt.Edge.TopEdge | Qt.Edge.LeftEdge,
            Qt.Edge.TopEdge | Qt.Edge.RightEdge,
            Qt.Edge.BottomEdge | Qt.Edge.LeftEdge,
            Qt.Edge.BottomEdge | Qt.Edge.RightEdge,
        )
        self._grips = [_ResizeGrip(host, e) for e in edges]
        self._position_grips()

    def _position_grips(self) -> None:
        if not self._grips:
            return
        if self.isMaximized() or self.isFullScreen():
            for grip in self._grips:
                grip.hide()
            return
        host = self.centralWidget()
        w, h, m = host.width(), host.height(), 6
        geoms = {
            Qt.Edge.TopEdge: (m, 0, w - 2 * m, m),
            Qt.Edge.BottomEdge: (m, h - m, w - 2 * m, m),
            Qt.Edge.LeftEdge: (0, m, m, h - 2 * m),
            Qt.Edge.RightEdge: (w - m, m, m, h - 2 * m),
            Qt.Edge.TopEdge | Qt.Edge.LeftEdge: (0, 0, m, m),
            Qt.Edge.TopEdge | Qt.Edge.RightEdge: (w - m, 0, m, m),
            Qt.Edge.BottomEdge | Qt.Edge.LeftEdge: (0, h - m, m, m),
            Qt.Edge.BottomEdge | Qt.Edge.RightEdge: (w - m, h - m, m, m),
        }
        for grip in self._grips:
            x, y, gw, gh = geoms[grip._edges]
            grip.setGeometry(x, y, gw, gh)
            grip.raise_()
            grip.show()

    def _apply_responsive(self) -> None:
        # The sidebar and the preview are shown when the toolbar buttons say so
        # and the window is wide enough: a narrow window drops the preview
        # first, then the sidebar, so the files keep a usable width. They come
        # back by themselves when the window widens again.
        # Without an archive there is nothing to preview: the start page and
        # the sidebar (recent archives) only.
        width = self.width()
        has_archive = self._backend is not None
        if hasattr(self, "_preview_panel"):
            self._preview_panel.setVisible(has_archive and self._preview_wanted and width >= 940)
        if hasattr(self, "_sidebar"):
            self._sidebar.setVisible(self._sidebar_wanted and width >= 720)
        self._fit_toolbar()

    def showEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        super().showEvent(event)  # type: ignore[misc]
        if MAC:
            # The traffic lights centred in the toolbar (see mac_titlebar.py).
            mac_titlebar.unify(int(self.winId()))
            # The lights move once the unified bar is laid out: measure after.
            QTimer.singleShot(0, self._fit_traffic_lights)
        elif WINDOWS:
            # The system's rounded corners, border and shadow (win_frame.py).
            win_frame.round_and_shadow(int(self.winId()))
        # The native window exists now (Qt may make a new one, e.g. on macOS
        # when a web page first needs a GPU surface): the mouse's back and
        # forward buttons are filtered there, for the whole window.
        self._mouse_nav.watch(self.windowHandle())

    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        super().resizeEvent(event)
        # No shadow gap when maximized (the window fills the screen).
        filled = self.isMaximized() or self.isFullScreen()
        m = 0 if filled else self._SHADOW_MARGIN
        self._outer.setContentsMargins(m, m, m, m)
        self._sync_window_corners(filled)
        self._position_grips()
        self._apply_responsive()
        self._place_quick_look()
        self._place_extract_sheet()

    def changeEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            # The state can change before or after the resize that goes with
            # it (it differs per platform): sync on both.
            self._sync_window_corners(self.isMaximized() or self.isFullScreen())

    def _sync_window_corners(self, filled: bool) -> None:
        """Square corners while the window fills the screen (maximized or full
        screen), like any maximized window; rounded otherwise. The close
        button's red follows, or its rounded corner would leave a dark notch
        at the top right. Also keeps the maximize button's icon right however
        the window got maximized (button, double click, Win+Up, snapping)."""
        if MAC:
            return
        targets = [
            self.findChild(QWidget, "windowRoot"),
            self.findChild(QWidget, "windowHeader"),
            getattr(self, "_preview_panel", None),
            getattr(self, "_close_button", None),
        ]
        for widget in targets:
            if widget is None or widget.property("square") == filled:
                continue
            widget.setProperty("square", filled)
            widget.style().unpolish(widget)
            widget.style().polish(widget)
            widget.update()
        button = getattr(self, "_max_button", None)
        if button is not None and button.property("windowMaximized") != self.isMaximized():
            button.setProperty("windowMaximized", self.isMaximized())
            button.setIcon(
                theme.symbol_icon(
                    "restore" if self.isMaximized() else "square", 14, theme.TEXT_SECONDARY
                )
            )
            button.setToolTip(tr("window.restore") if self.isMaximized() else tr("window.maximize"))

    # ------------------------------------------------------------- lifecycle
    def closeEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        if self._saving:
            # The original stays untouched until a save finishes, so stopping
            # one is always safe; it just loses the new version.
            choice = soft_dialog.confirm(
                self,
                tr("save.busy_title"),
                tr("save.quit_text"),
                [(tr("save.keep_saving"), False, True), (tr("save.cancel_and_quit"), True, False)],
            )
            if choice is not True:
                event.ignore()
                self._show_save_dialog()
                return
            self._save_worker.cancel()
            self._save_worker.wait()
            if self._backend is not None:
                self._backend.discard_changes()
        if not self._confirm_discard_if_dirty():
            event.ignore()
            return
        if self._settings.remember_window:
            self._settings.window_geometry = self.saveGeometry()
            self._settings.sync()
        # Release any preview media (unlocks a spilled temp file) before pruning.
        self._clear_preview_widget()
        self._temp.clear_preview()  # drop the last preview file regardless
        if self._temp.prune_on_exit():
            self._temp.prune()
        if self._backend is not None:
            self._backend.close()
        super().closeEvent(event)
