from __future__ import annotations

import contextlib

from PySide6.QtCore import QEvent, QObject, QSize, Qt
from PySide6.QtGui import QColor, QKeySequence, QPainter, QShortcut
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from archy.i18n import tr
from archy.services.preview import PreviewKind, kind_for_name
from archy.ui import theme
from archy.ui.elided_label import ElidedLabel

# Quick Look: the selected file large, over the window, with the same preview
# as the column (the preview widget moves into it and back, like full screen).
# Space opens it from the list and closes it again; for a video or music Space
# keeps playing and pausing (that is what you want there), and Quick Look
# opens with its button. The arrow keys go to the previous and next file, Esc
# or a click beside the card closes it.

_PLAYABLE = (PreviewKind.VIDEO, PreviewKind.AUDIO)


class QuickLook(QWidget):
    """The dimmed window with the card holding one preview."""

    def __init__(self, parent: QWidget, on_close, on_step, on_extract, on_full) -> None:  # noqa: ANN001
        super().__init__(parent)
        self.setObjectName("quickLook")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)
        self._on_close = on_close
        self._content: QWidget | None = None
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        # Keys as shortcuts on this widget, not a filter on the application:
        # that one sees every event of a web page's internals too, and
        # crashed on them (macOS, QtWebEngine). A field that takes the key
        # itself (typing, the find bar) keeps it.
        for keys, slot in (
            ("Esc", self.close_look),
            ("Space", self._space),
            ("Left", lambda: on_step(-1)),
            ("Up", lambda: on_step(-1)),
            ("Right", lambda: on_step(1)),
            ("Down", lambda: on_step(1)),
        ):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            shortcut.activated.connect(slot)

        self._card = QFrame(self)
        self._card.setObjectName("quickLookCard")
        col = QVBoxLayout(self._card)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(0)

        head = QFrame()
        head.setObjectName("quickLookHead")
        row = QHBoxLayout(head)
        row.setContentsMargins(16, 0, 8, 0)
        row.setSpacing(6)
        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(0)
        self.title = ElidedLabel("", Qt.TextElideMode.ElideMiddle)
        self.title.setObjectName("quickLookTitle")
        self.sub = ElidedLabel("")
        self.sub.setObjectName("quickLookSub")
        titles.addWidget(self.title)
        titles.addWidget(self.sub)
        row.addLayout(titles, stretch=1)
        for icon, tip, slot in (
            ("chevron_left", tr("preview.previous"), lambda: on_step(-1)),
            ("chevron_right", tr("preview.next"), lambda: on_step(1)),
            ("download", tr("preview.extract"), on_extract),
            ("fullscreen", tr("preview.fullscreen"), on_full),
            ("x", tr("quicklook.close"), self.close_look),
        ):
            button = QToolButton()
            button.setObjectName("quickLookButton")
            button.setIcon(theme.symbol_icon(icon, 18, "#C7CED3"))
            button.setIconSize(QSize(18, 18))
            button.setToolTip(tip)
            button.clicked.connect(lambda _c=False, s=slot: s())
            row.addWidget(button)
        col.addWidget(head)

        self._body = QWidget()
        self._body.setObjectName("quickLookBody")
        self._body_layout = QVBoxLayout(self._body)
        self._body_layout.setContentsMargins(12, 12, 12, 12)
        col.addWidget(self._body, stretch=1)
        self.hide()

    # ------------------------------------------------------------ content
    @property
    def content(self) -> QWidget | None:
        return self._content

    def set_content(self, widget: QWidget) -> None:
        """Show ``widget``; the one shown before is released and deleted
        (the column does the same when it shows another file)."""
        old = self._content
        if old is not None and old is not widget:
            self._body_layout.removeWidget(old)
            cleanup = getattr(old, "_zx_cleanup", None)
            if callable(cleanup):
                with contextlib.suppress(Exception):  # cleanup is best-effort
                    cleanup()
            old.deleteLater()
        self._content = widget
        self._body_layout.addWidget(widget)
        widget.show()
        if hasattr(widget, "_zx_toggle") or hasattr(widget, "_video_player"):
            widget.setFocus()  # Space plays and pauses
        else:
            self.setFocus()

    def take_content(self) -> QWidget | None:
        widget, self._content = self._content, None
        if widget is not None:
            self._body_layout.removeWidget(widget)
        return widget

    def release(self) -> None:
        """Let go of the preview shown (a video stops) before closing."""
        widget = self.take_content()
        if widget is None:
            return
        cleanup = getattr(widget, "_zx_cleanup", None)
        if callable(cleanup):
            with contextlib.suppress(Exception):  # cleanup is best-effort
                cleanup()
        widget.deleteLater()

    def set_titles(self, title: str, sub: str) -> None:
        self.title.setText(title)
        self.sub.setText(sub)
        self.sub.setVisible(bool(sub))

    # ------------------------------------------------------------ layout
    def place(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        self.setGeometry(parent.rect())
        width = min(int(self.width() * 0.88), 1200)
        height = min(int(self.height() * 0.88), 820)
        self._card.setGeometry(
            (self.width() - width) // 2, (self.height() - height) // 2, width, height
        )
        self.raise_()

    def open_look(self) -> None:
        self.place()
        self.show()
        self.raise_()

    def close_look(self) -> None:
        self._on_close()

    def _space(self) -> None:
        """Play or pause a video or music; close for anything else."""
        toggle = getattr(self._content, "_zx_toggle", None)
        if toggle is not None:
            toggle()
        else:
            self.close_look()

    def paintEvent(self, _event) -> None:  # noqa: ANN001, N802 - Qt override
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 115))

    def mousePressEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        if not self._card.geometry().contains(event.position().toPoint()):
            self.close_look()  # a click beside the card
            return
        super().mousePressEvent(event)


class _ListSpace(QObject):
    """Space in the file list: play or pause a video or music, Quick Look for
    any other file (and closing it again)."""

    def __init__(self, window) -> None:  # noqa: ANN001 - MainWindow
        super().__init__(window)
        self._window = window

    def eventFilter(self, _obj, event) -> bool:  # noqa: ANN001, N802 - Qt override
        if event.type() != QEvent.Type.KeyPress or event.key() != Qt.Key.Key_Space:
            return False
        if event.modifiers() & ~Qt.KeyboardModifier.KeypadModifier:
            return False  # Ctrl+Space and the like keep their own meaning
        return self._window._space_in_list()


class QuickLookMixin:
    """Quick Look and the Space key.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    def _init_quick_look(self) -> None:
        self._list_space = _ListSpace(self)
        for view in (self._table, self._compact, self._grid):
            view.installEventFilter(self._list_space)

    def _space_in_list(self) -> bool:
        if self._ql is not None:
            self.close_quick_look()
            return True
        current = self._selection.currentIndex()
        node = self._node_at(current) if current.isValid() else None
        if node is None or node.is_dir:
            return False
        if kind_for_name(node.name) in _PLAYABLE:
            widget = self._shown_preview()
            toggle = getattr(widget, "_zx_toggle", None) if widget is not None else None
            if toggle is not None:
                toggle()
                return True
            return False
        self.open_quick_look()
        return True

    def _shown_preview(self) -> QWidget | None:
        item = self._preview_layout.itemAt(0)
        return item.widget() if item is not None else None

    def _quick_look_possible(self) -> bool:
        current = self._selection.currentIndex()
        node = self._node_at(current) if current.isValid() else None
        return node is not None and not node.is_dir and self._fs_window is None

    def toggle_quick_look(self) -> None:
        if self._ql is not None:
            self.close_quick_look()
        else:
            self.open_quick_look()

    def open_quick_look(self) -> None:
        """Show the current file large. The preview is made again inside Quick
        Look (and again in the column when it closes) rather than moved: a
        video or a web page does not survive being moved to another parent
        on macOS (the video vanished, a page crashed)."""
        if self._ql is not None or not self._quick_look_possible():
            return
        node = self._node_at(self._selection.currentIndex())
        self._stage_editor()  # typing in the column is kept as an unsaved change
        look = QuickLook(
            self.centralWidget(),
            self.close_quick_look,
            self._navigate_media,
            self.extract_selected,
            self._quick_look_full_screen,
        )
        self._ql = look
        look.set_titles(self._preview_title.full_text(), self._preview_sub.full_text())
        look.open_look()
        # The column lets go of its preview (a video stops) and says where it is.
        self._keep_media_place(self._shown_preview())
        self._show_stage_overlay(False)
        self._clear_preview_widget()
        hint = QLabel(tr("quicklook.shown"))
        hint.setObjectName("previewHint")
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview_layout.addWidget(hint)
        self._req_id += 1
        self._preview_node(node, self._req_id)  # lands in Quick Look

    def close_quick_look(self, *, restore: bool = True) -> None:
        look = self._ql
        if look is None:
            return
        self._stage_editor()  # typing in Quick Look is kept too
        self._ql = None
        self._keep_media_place(look.content)
        look.release()
        look.hide()
        look.deleteLater()
        self._req_id += 1  # a preview still loading for Quick Look stops
        if restore:
            current = self._selection.currentIndex()
            node = self._node_at(current) if current.isValid() else None
            if node is not None and not node.is_dir:
                self._preview_node(node, self._req_id)
            else:
                self._show_folder_summary()
        self._current_view().setFocus()

    # -------------------------------------------- where a video or song was
    def _keep_media_place(self, widget: QWidget | None) -> None:
        """Remember where a video or song is (and whether it plays), so the
        preview made next for the same file goes on from there."""
        player = getattr(widget, "_video_player", None) if widget is not None else None
        current = self._selection.currentIndex()
        node = self._node_at(current) if current.isValid() else None
        if player is None or node is None:
            self._media_place = None
            return
        playing = player.playbackState() == type(player).PlaybackState.PlayingState
        self._media_place = (node.path, player.position(), playing)

    def _resume_media_place(self, widget: QWidget) -> None:
        """A new preview of the file just left: the same position, playing
        again if it was."""
        place = getattr(self, "_media_place", None)
        player = getattr(widget, "_video_player", None)
        if place is None or player is None:
            return
        self._media_place = None
        current = self._selection.currentIndex()
        node = self._node_at(current) if current.isValid() else None
        path, position, playing = place
        if node is None or node.path != path:
            return
        status = type(player).MediaStatus

        def resume() -> None:
            player.setPosition(position)
            toggle = getattr(widget, "_zx_toggle", None)
            if playing and toggle is not None:
                toggle()  # through the bar's own button, so its icon follows

        if player.mediaStatus() in (status.LoadedMedia, status.BufferedMedia):
            resume()
            return

        def on_status(value) -> None:  # noqa: ANN001
            if value in (status.LoadedMedia, status.BufferedMedia):
                player.mediaStatusChanged.disconnect(on_status)
                resume()

        player.mediaStatusChanged.connect(on_status)

    def _quick_look_full_screen(self) -> None:
        self.close_quick_look()
        self.toggle_fullscreen()

    def _place_quick_look(self) -> None:
        if self._ql is not None:
            self._ql.place()
