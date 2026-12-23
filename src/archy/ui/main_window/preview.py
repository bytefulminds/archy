from __future__ import annotations

import contextlib
import posixpath
from urllib.parse import unquote

from PySide6.QtCore import (
    QEvent,
    QItemSelectionModel,
    QSize,
    Qt,
    QTimer,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from archy.core import memory
from archy.core.errors import ArchiveError, EncryptedArchiveError
from archy.core.tree import TreeNode
from archy.i18n import tr
from archy.services import file_details
from archy.services.encrypted_device import EncryptedBlobDevice, ReaderDevice
from archy.services.formatting import format_modified, format_ratio, format_size
from archy.services.image_decode import describing
from archy.services.preview import PreviewKind, kind_for_name
from archy.services.providers import (
    build_preview_widget,
    build_preview_widget_from_device,
    details_of,
    make_text_preview,
)
from archy.services.text_decode import decode_text, looks_binary
from archy.ui import soft_dialog, theme
from archy.ui.archive_model import (
    category_of,
)
from archy.ui.elided_label import ElidedLabel
from archy.ui.main_window.chrome import (
    FullscreenWindow as _FullscreenWindow,
)
from archy.ui.main_window.constants import (
    _EDITOR_MAX,
    _MEDIA_KINDS,
    _NAV_KINDS,
    _PREVIEW_SIZE_LIMIT,
    _TEXT_PREVIEW_BYTES,
    _VIDEO_COPIES,
    _VIDEO_COPIES_BUFFERED,
    category_label,
)
from archy.ui.widgets import IconLabel

# Where the value goes in an "info.*" text ("Size: {value}"), to split it into
# the label and the value of an All details row.
_SPLIT = "\x00"

# Stylesheets and images a page refers to, read from the archive.
_RESOURCE_MAX_BYTES = 8 * 1024 * 1024


class PreviewMixin:
    """Builds and drives the preview pane (media chrome, loading, display).

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    # ------------------------------------------------------------- preview
    def _build_preview_panel(self) -> QWidget:
        """One column, top to bottom: the preview, the name with one line of
        what it is (pixels, pages, length), "All details", and the actions."""
        panel = QFrame()
        panel.setObjectName("previewPanel")
        panel.setMinimumWidth(360)
        col = QVBoxLayout(panel)
        col.setContentsMargins(12, 12, 12, 12)
        col.setSpacing(12)

        self._preview_container = QWidget()
        self._preview_container.setObjectName("imageStage")
        self._preview_layout = QVBoxLayout(self._preview_container)
        self._preview_layout.setContentsMargins(0, 0, 0, 0)
        self._build_stage_overlay(self._preview_container)
        self._preview_container.installEventFilter(self)
        col.addWidget(self._preview_container, stretch=1)

        # The name, and previous / next for files without side arrows
        # (documents); the arrow keys and the image's own arrows do the same.
        name_row = QHBoxLayout()
        name_row.setContentsMargins(0, 0, 0, 0)
        name_row.setSpacing(4)
        titles = QVBoxLayout()
        titles.setContentsMargins(0, 0, 0, 0)
        titles.setSpacing(2)
        self._preview_title = ElidedLabel(tr("preview.none_selected"), Qt.TextElideMode.ElideMiddle)
        self._preview_title.setObjectName("previewTitle")
        self._preview_sub = ElidedLabel("")
        self._preview_sub.setObjectName("previewSub")
        for label in (self._preview_title, self._preview_sub):
            label.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        titles.addWidget(self._preview_title)
        titles.addWidget(self._preview_sub)
        name_row.addLayout(titles, stretch=1)
        self._prev_button = self._preview_action(
            "chevron_left", tr("preview.previous"), lambda: self._navigate_media(-1)
        )
        self._next_button = self._preview_action(
            "chevron_right", tr("preview.next"), lambda: self._navigate_media(1)
        )
        name_row.addWidget(self._prev_button, alignment=Qt.AlignmentFlag.AlignTop)
        name_row.addWidget(self._next_button, alignment=Qt.AlignmentFlag.AlignTop)
        col.addLayout(name_row)

        # All details: what the file info used to show in a dialog, folded
        # away until asked for (remembered).
        self._info_button = QToolButton()
        self._info_button.setObjectName("detailsToggle")
        self._info_button.setCheckable(True)
        self._info_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._info_button.setText(tr("preview.all_details"))
        self._info_button.setIconSize(QSize(14, 14))
        self._info_button.toggled.connect(self._on_details_toggled)
        self._info_button.setEnabled(False)
        col.addWidget(self._info_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self._details_box = QFrame()
        self._details_box.setObjectName("detailsBox")
        self._details_grid = QGridLayout(self._details_box)
        self._details_grid.setContentsMargins(18, 0, 0, 0)
        self._details_grid.setHorizontalSpacing(12)
        self._details_grid.setVerticalSpacing(4)
        self._details_grid.setColumnStretch(1, 1)
        self._details_box.hide()
        col.addWidget(self._details_box)

        # The actions for the shown file (the toolbar's Extract acts on the
        # selection or the whole archive).
        actions = QHBoxLayout()
        actions.setContentsMargins(0, 0, 0, 0)
        actions.setSpacing(8)
        self._extract_menu_button = QPushButton(tr("preview.extract"))
        self._extract_menu_button.setIcon(theme.symbol_icon("download", 16, theme.TEXT_PRIMARY))
        self._extract_menu_button.clicked.connect(self.extract_selected)
        self._extract_menu_button.setEnabled(False)
        self._fullscreen_button = QPushButton(tr("preview.fullscreen"))
        self._fullscreen_button.setIcon(theme.symbol_icon("fullscreen", 16, theme.TEXT_PRIMARY))
        self._fullscreen_button.clicked.connect(self.toggle_fullscreen)
        self._fullscreen_button.setEnabled(False)
        self._quick_look_button = QPushButton(tr("quicklook.open"))
        self._quick_look_button.setIcon(theme.symbol_icon("eye", 16, theme.TEXT_PRIMARY))
        self._quick_look_button.setToolTip(tr("quicklook.tip"))
        self._quick_look_button.clicked.connect(self.toggle_quick_look)
        actions.addWidget(self._extract_menu_button)
        actions.addWidget(self._quick_look_button)
        actions.addWidget(self._fullscreen_button)
        actions.addStretch(1)
        self._preview_actions = QWidget()
        self._preview_actions.setLayout(actions)
        col.addWidget(self._preview_actions)

        self._details = []
        self._details_node: TreeNode | None = None
        self._set_details_open(self._settings.details_open)
        self._show_placeholder(tr("preview.select_file"))
        return panel

    # ------------------------------------------------------- All details
    def _set_details_open(self, on: bool) -> None:
        self._info_button.blockSignals(True)
        self._info_button.setChecked(on)
        self._info_button.blockSignals(False)
        self._info_button.setIcon(
            theme.symbol_icon("chevron_down" if on else "chevron_right", 14, theme.TEXT_SECONDARY)
        )
        self._details_box.setVisible(on and self._info_button.isEnabled())

    def _on_details_toggled(self, on: bool) -> None:
        self._set_details_open(on)
        self._settings.set("preview/details_open", on)
        if on:
            self._fill_details()

    def _show_file_info(self) -> None:
        """The file's details (the former info dialog): open All details."""
        if self._info_button.isEnabled():
            self._on_details_toggled(True)

    def _fact_rows(self, node: TreeNode) -> list[tuple[str, str]]:
        rows = [(tr("info.type", value=_SPLIT), category_label(category_of(node)))]
        rows.append((tr("info.size", value=_SPLIT), format_size(node.size)))
        compressed = node.entry.compressed_size if node.entry is not None else None
        if compressed is not None:
            rows.append((tr("info.compressed", value=_SPLIT), format_size(compressed)))
            rows.append((tr("info.ratio", value=_SPLIT), format_ratio(node.size, compressed)))
        if node.modified is not None:
            rows.append((tr("info.modified", value=_SPLIT), format_modified(node.modified)))
        rows.extend((tr(key, value=_SPLIT), value) for key, value in self._details)
        rows.append((tr("info.path", value=_SPLIT), node.path))
        facts = []
        for template, value in rows:
            # "Size: {value}" gives the label "Size" and the value as written
            # ("Path: /{value}" keeps its "/").
            head, _, tail = template.partition(_SPLIT)
            label = head.rstrip(" :/")
            facts.append((label, head[len(label) :].lstrip(": ") + value + tail))
        return facts

    def _fill_details(self) -> None:
        grid = self._details_grid
        while grid.count():
            item = grid.takeAt(0)
            if item.widget() is not None:
                item.widget().deleteLater()
        node = self._details_node
        if node is None or node.is_dir:
            return
        for row, (label, value) in enumerate(self._fact_rows(node)):
            key = QLabel(label)
            key.setObjectName("detailsKey")
            val = QLabel(value)
            val.setObjectName("detailsValue")
            val.setWordWrap(True)
            val.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            grid.addWidget(key, row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(val, row, 1)

    def _set_details_node(self, node: TreeNode | None) -> None:
        """The file All details is about (None: nothing to detail)."""
        self._details_node = node if node is not None and not node.is_dir else None
        self._info_button.setEnabled(self._details_node is not None)
        self._info_button.setVisible(self._details_node is not None)
        self._details_box.setVisible(
            self._details_node is not None and self._info_button.isChecked()
        )
        if self._details_box.isVisibleTo(self._details_box.parentWidget()):
            self._fill_details()

    # --------------------------------------------------- folder summary
    def _show_folder_summary(self, node: TreeNode | None = None) -> None:
        """Nothing selected (or a folder selected): what that folder holds,
        with its icon in the preview's place."""
        folder = node if node is not None else (self._nav[-1] if self._nav else None)
        if folder is None:
            self._show_placeholder(tr("preview.select_file"))
            return
        root = bool(self._nav) and folder is self._nav[0]
        name = (self._archive_label or folder.name) if root else folder.name
        total = sum(child.size for child in folder.children.values() if not child.is_dir)
        items = tr("count.items", count=len(folder.children))
        sub = f"{items} · {format_size(total)}"
        hint = tr("preview.folder_hint") if node is not None else tr("preview.select_file")
        self._show_placeholder(hint, icon="archive" if root else "folder")
        self._set_preview_title(name, sub)

    # ------------------------------------------------ on-image stage overlay
    def _build_stage_overlay(self, stage: QWidget) -> None:
        """Floating controls drawn over the image stage: left/right nav chevrons
        and a bottom-centre zoom pill (zoom out / % / zoom in | rotate | full)."""
        self._stage_nav_prev = self._stage_nav_button(
            stage, "chevron_left", lambda: self._navigate_media(-1)
        )
        self._stage_nav_next = self._stage_nav_button(
            stage, "chevron_right", lambda: self._navigate_media(1)
        )

        self._stage_controls = QFrame(stage)
        self._stage_controls.setObjectName("stageControls")
        row = QHBoxLayout(self._stage_controls)
        row.setContentsMargins(6, 5, 6, 5)
        row.setSpacing(2)
        zoom_out = self._stage_pill_button(
            "zoom_out", tr("preview.zoom_out"), self._zoom_out_preview
        )
        self._stage_zoom_val = QLabel("100%")
        self._stage_zoom_val.setObjectName("stageZoomVal")
        self._stage_zoom_val.setAlignment(Qt.AlignmentFlag.AlignCenter)
        zoom_in = self._stage_pill_button("zoom_in", tr("preview.zoom_in"), self._zoom_in_preview)
        divider = QLabel("│")
        divider.setObjectName("stageDivider")
        rotate = self._stage_pill_button("rotate_right", tr("preview.rotate"), self._rotate_preview)
        full = self._stage_pill_button(
            "fullscreen", tr("preview.fullscreen"), self.toggle_fullscreen
        )
        slideshow = self._stage_pill_button("play", tr("slideshow.start"), self.start_slideshow)
        row.addWidget(zoom_out)
        row.addWidget(self._stage_zoom_val)
        row.addWidget(zoom_in)
        row.addWidget(divider)
        row.addWidget(rotate)
        row.addWidget(full)
        row.addWidget(slideshow)

        self._stage_overlay_widgets = (
            self._stage_nav_prev,
            self._stage_nav_next,
            self._stage_controls,
        )
        self._show_stage_overlay(False)

    def _stage_nav_button(self, parent: QWidget, icon: str, slot) -> QToolButton:  # noqa: ANN001
        button = QToolButton(parent)
        button.setObjectName("stageNav")
        button.setIcon(theme.symbol_icon(icon, 20, theme.TEXT_PRIMARY))
        button.setIconSize(QSize(20, 20))
        button.setFixedSize(30, 30)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(slot)
        return button

    def _stage_pill_button(self, icon: str, tip: str, slot) -> QToolButton:  # noqa: ANN001
        button = QToolButton()
        button.setObjectName("stageZoom")
        button.setIcon(theme.symbol_icon(icon, 18, "#DFE7EC"))
        button.setIconSize(QSize(18, 18))
        button.setFixedSize(26, 26)
        button.setToolTip(tip)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(slot)
        return button

    def _show_stage_overlay(self, visible: bool) -> None:
        for widget in self._stage_overlay_widgets:
            widget.setVisible(visible)
        if visible:
            self._position_stage_overlay()

    def _position_stage_overlay(self) -> None:
        stage = self._preview_container
        w, h = stage.width(), stage.height()
        cy = (h - 30) // 2
        self._stage_nav_prev.move(24, cy)
        self._stage_nav_next.move(w - 30 - 24, cy)
        # Room for the widest readout, so the pill neither clips "100%" nor
        # changes width while zooming.
        label = self._stage_zoom_val
        label.ensurePolished()
        label.setMinimumWidth(label.fontMetrics().horizontalAdvance("8888%") + 10)
        self._stage_controls.adjustSize()
        cw = self._stage_controls.width()
        self._stage_controls.move((w - cw) // 2, h - self._stage_controls.height() - 22)
        for widget in self._stage_overlay_widgets:
            widget.raise_()

    def _current_image_view(self):  # noqa: ANN201
        item = self._preview_layout.itemAt(0)
        widget = item.widget() if item else None
        return getattr(widget, "_zx_image_view", None) if widget else None

    def _zoom_in_preview(self) -> None:
        view = self._current_image_view()
        if view is not None:
            view.zoom_in()

    def _zoom_out_preview(self) -> None:
        view = self._current_image_view()
        if view is not None:
            view.zoom_out()

    def _rotate_preview(self) -> None:
        # The rotate glyph points counter-clockwise, so rotate that way to match.
        view = self._current_image_view()
        if view is not None:
            view.rotate_ccw()

    def _on_preview_scale_changed(self, percent: int) -> None:
        self._stage_zoom_val.setText(f"{percent}%")
        if self._stage_controls.isVisible():
            self._position_stage_overlay()  # the pill fits the new text

    def eventFilter(self, obj, event) -> bool:  # noqa: ANN001, N802
        if obj is self._preview_container and event.type() == QEvent.Type.Resize:
            self._position_stage_overlay()
        return super().eventFilter(obj, event)

    def _preview_action(self, icon_name: str, tip: str, slot) -> QToolButton:  # noqa: ANN001
        button = QToolButton()
        button.setObjectName("previewAction")
        button.setAutoRaise(True)
        button.setIcon(theme.symbol_icon(icon_name, 20, theme.TEXT_SECONDARY))
        button.setIconSize(QSize(20, 20))
        button.setToolTip(tip)
        button.clicked.connect(slot)
        button.setEnabled(False)
        return button

    # ------------------------------------------------------------- preview
    def _clear_preview_widget(self) -> None:
        while self._preview_layout.count():
            item = self._preview_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                # Release media resources (stop players, close documents/buffers,
                # let go of any spilled temp file) before the widget is deleted.
                cleanup = getattr(widget, "_zx_cleanup", None)
                if callable(cleanup):
                    with contextlib.suppress(Exception):  # cleanup is best-effort
                        cleanup()
                widget.deleteLater()

    def _clear_editor(self) -> None:
        self._editor = None
        self._editing_node = None
        self._edit_encoding = "utf-8"
        self._update_save_action()

    def _set_preview_widget(self, widget: QWidget, *, full_bleed: bool = False) -> None:
        # While fullscreen, previews render into the fullscreen window instead of
        # the side panel (so arrow-key navigation shows there).
        self._bind_details(widget)
        if self._fs_window is not None:
            self._fs_window.set_content(widget)
            return
        if self._ql is not None:
            # Quick Look is open: the next file shows there, large.
            self._ql.set_content(widget)
            self._resume_media_place(widget)
            return
        # Controls/inputs keep a 10px margin from the window edges; only pannable
        # media (images, PDF) is shown edge to edge.
        self._clear_preview_widget()
        if full_bleed:
            self._preview_layout.setContentsMargins(0, 0, 0, 0)
        else:
            self._preview_layout.setContentsMargins(8, 8, 8, 8)
        self._preview_layout.addWidget(widget)
        self._bind_stage_overlay(widget)
        self._resume_media_place(widget)  # back from Quick Look: where it was
        # A video preview takes keyboard focus so Space (play/pause) and the
        # wheel (frame-step while paused) work right after selecting it.
        if hasattr(widget, "_video_player"):
            widget.setFocus()

    def _bind_details(self, widget: QWidget) -> None:
        """Show what the preview knows about the file (pixels, pages, length,
        lines) under its name, now or when the preview finds out."""
        source = getattr(widget, "_zx_details", None)
        if source is None:
            return  # a loading or message widget: keep the line as it is

        def show() -> None:
            shown_elsewhere = any(
                holder is not None and holder.isAncestorOf(widget)
                for holder in (self._fs_window, self._ql)
            )
            if self._preview_layout.indexOf(widget) < 0 and not shown_elsewhere:
                return  # no longer the shown preview
            self._details = list(source.items)
            if source.items:
                self._preview_sub.setText(file_details.subtitle(source.items))
                self._preview_sub.setVisible(True)
                if self._ql is not None:
                    self._ql.set_titles(
                        self._preview_title.full_text(), self._preview_sub.full_text()
                    )
            if self._details_box.isVisibleTo(self._details_box.parentWidget()):
                self._fill_details()

        source.changed.connect(show)
        QTimer.singleShot(0, show)  # after the widget is placed

    def _bind_stage_overlay(self, widget: QWidget) -> None:
        """Show the on-image zoom pill / nav chevrons only for image previews and
        keep the zoom readout in sync with the viewer."""
        view = getattr(widget, "_zx_image_view", None)
        has_image = view is not None
        if has_image:
            view.set_fill_mode(self._settings.preview_fill)
            view.scale_changed.connect(self._on_preview_scale_changed)
            self._on_preview_scale_changed(view.zoom_percent())
        self._show_stage_overlay(has_image)

    def _show_placeholder(self, text: str, *, icon: str | None = None) -> None:
        if self._preview_frozen:
            return  # the list is updated under a preview that stays (frame grab)
        self._clear_editor()
        self._set_fullscreenable(False)
        self._set_nav_enabled(False)
        self._set_preview_title(tr("preview.none_selected"), "")
        self._set_details_node(None)
        self._preview_actions.hide()
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.setContentsMargins(24, 24, 24, 24)
        box.setSpacing(12)
        box.addStretch(1)
        if icon is not None:
            box.addWidget(
                IconLabel(icon, 72, theme.ACCENT_TEXT), alignment=Qt.AlignmentFlag.AlignHCenter
            )
        label = QLabel(text)
        label.setObjectName("previewHint")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setWordWrap(True)
        box.addWidget(label)
        box.addStretch(1)
        self._set_preview_widget(holder)
        self._temp.clear_preview()

    def _show_loading(self, name: str) -> None:
        # An animated (indeterminate) bar, so a slow decode never looks hung.
        holder = QWidget()
        box = QVBoxLayout(holder)
        box.setContentsMargins(24, 24, 24, 24)
        box.setSpacing(14)
        box.addStretch(1)
        label = QLabel(tr("preview.loading", name=name))
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        label.setWordWrap(True)
        bar = QProgressBar()
        bar.setObjectName("loadingBar")
        bar.setRange(0, 0)  # indeterminate: the chunk animates
        bar.setTextVisible(False)
        bar.setFixedWidth(240)
        box.addWidget(label)
        box.addWidget(bar, alignment=Qt.AlignmentFlag.AlignHCenter)
        box.addStretch(1)
        self._set_preview_widget(holder)

    def _set_preview_title(self, title: str, sub: str) -> None:
        self._preview_title.setText(title)
        self._preview_sub.setText(sub)
        self._preview_sub.setVisible(bool(sub))
        if getattr(self, "_ql", None) is not None:
            self._ql.set_titles(title, sub)
        self._details = []

    def _show_file_header(self, node: TreeNode, count: int = 1) -> None:
        """The name, a first line (the kind and size, until the preview knows
        more), All details and the actions for the shown file."""
        cat = category_of(node)
        sub = f"{category_label(cat)} · {format_size(node.size)}"
        if node.modified is not None:
            sub += f" · {format_modified(node.modified)}"
        self._set_preview_title(node.name, sub)
        self._set_details_node(node)
        self._extract_menu_button.setText(
            tr("preview.extract") if count <= 1 else tr("toolbar.extract_n", count=count)
        )
        self._preview_actions.show()

    def _media_size_limit(self, kind: PreviewKind, node: TreeNode | None = None) -> int:
        # Video plays from a memory buffer, so large clips play when there is
        # room - measured live against spare RAM (free minus the reserve always
        # left for the OS, see archy.core.memory). Reading it briefly holds the
        # bytes up to three times (archive read + result + the player's copy);
        # one already in the folder buffer only needs the player's copy. Too
        # big: the temp-file fallback (if on) or a "too large" message, never a
        # machine that runs out of memory.
        if kind in (PreviewKind.VIDEO, PreviewKind.AUDIO):
            buffered = (
                node is not None
                and node.entry is not None
                and self._backend is not None
                and self._backend.has_buffered(node.entry.path)
            )
            fits = memory.spare() // (_VIDEO_COPIES_BUFFERED if buffered else _VIDEO_COPIES)
            fixed = memory.limits().video_memory_bytes  # Settings > Advanced
            return fits if fixed is None else min(fits, fixed)
        return _PREVIEW_SIZE_LIMIT

    def _set_fullscreenable(self, flag: bool) -> None:
        self._fullscreenable = flag
        self._fullscreen_action.setEnabled(flag)
        self._fullscreen_button.setEnabled(flag)

    def _set_nav_enabled(self, flag: bool) -> None:
        """Enable the prev/next arrows above the preview. Used for every
        previewable file (documents included, since they have no side chevrons);
        at the ends of the folder a click simply does nothing."""
        for button in (self._prev_button, self._next_button):
            button.setEnabled(flag)
            button.setVisible(flag)  # no arrows next to a folder's name

    def toggle_fullscreen(self) -> None:
        if self._fs_window is not None:
            self._fs_window.close()
            return
        if not self._fullscreenable:
            return
        item = self._preview_layout.itemAt(0)
        widget = item.widget() if item else None
        if widget is None:
            return
        self._req_id += 1  # ignore any pending preview load while fullscreen
        self._preview_layout.removeWidget(widget)
        self._fs_window = _FullscreenWindow(
            widget, self._exit_fullscreen, self._navigate_by_hand, self._toggle_slideshow
        )
        self._fs_window.showFullScreen()

    def _navigate_media(
        self,
        step: int,
        kinds=_NAV_KINDS,  # noqa: ANN001
        *,
        wrap: bool = False,
        accept=None,  # noqa: ANN001 - (TreeNode) -> bool, an extra condition
    ) -> bool:
        """Select the previous/next file of ``kinds`` in the list; with
        ``wrap`` past the end it starts again at the other end. False when
        there is none."""
        rows = self._proxy.rowCount()
        current = self._selection.currentIndex()
        row = current.row() if current.isValid() else -1
        r = row
        for _ in range(rows + 1):
            r += step
            if r < 0 or r >= rows:
                if not wrap or rows == 0:
                    return False  # no more previewable files in this direction
                r = 0 if step > 0 else rows - 1
            if r == row:
                return False  # around once: nothing else of that kind
            index = self._proxy.index(r, 0)
            node = self._node_at(index)
            if (
                node is not None
                and not node.is_dir
                and kind_for_name(node.name) in kinds
                and (accept is None or accept(node))
            ):
                self._selection.setCurrentIndex(
                    index,
                    QItemSelectionModel.SelectionFlag.ClearAndSelect
                    | QItemSelectionModel.SelectionFlag.Rows,
                )  # drives the preview (into fullscreen if active)
                self._current_view().scrollTo(index)
                return True
        return False

    # ----------------------------------------------------------- slideshow
    # A slideshow shows the photos of the folder full screen, one after
    # another: only those Archy can show (a thumbnail or preview can be made,
    # not too large for memory); a photo that turns out not to decode is
    # skipped as well. A bar over the picture (it appears when the mouse
    # moves) has previous, play/pause, next, the time per photo and stop.
    def _slideshow_active(self) -> bool:
        return self._fs_window is not None and getattr(self._fs_window, "bar", None) is not None

    def _slide_ok(self, node: TreeNode) -> bool:
        entry = node.entry
        if entry is None or node.path in getattr(self, "_slideshow_skip", set()):
            return False
        if node.size > self._media_size_limit(PreviewKind.IMAGE, node):
            return False
        return self._thumbs.can_show(entry)

    def _slide(self, step: int) -> bool:
        return self._navigate_media(step, (PreviewKind.IMAGE,), wrap=True, accept=self._slide_ok)

    def _navigate_by_hand(self, step: int) -> None:
        """Left/Right in full screen (and the bar's arrows): in a slideshow
        the next photo, restarting its clock; otherwise the next file."""
        if self._slideshow_active():
            self._slide(step)
        else:
            self._navigate_media(step)
        timer = getattr(self, "_slideshow_timer", None)
        if timer is not None and timer.isActive():
            timer.start()

    def start_slideshow(self) -> None:
        """Show the photos of the folder one after another, full screen."""
        if self._req_kind is not PreviewKind.IMAGE and self._fs_window is None:
            return
        if self._fs_window is None:
            self.toggle_fullscreen()
        if self._fs_window is None:
            return
        timer = getattr(self, "_slideshow_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.timeout.connect(self._slideshow_step)
            self._slideshow_timer = timer
        self._slideshow_skip: set[str] = set()
        seconds = self._settings.slideshow_seconds
        bar = self._fs_window.enable_slideshow_bar(
            on_prev=lambda: self._navigate_by_hand(-1),
            on_toggle=self._toggle_slideshow,
            on_next=lambda: self._navigate_by_hand(1),
            on_seconds=self._set_slideshow_seconds,
            on_stop=self._fs_window.close,
        )
        bar.set_seconds(seconds)
        bar.set_playing(True)
        timer.start(seconds * 1000)
        self._fs_window.show_toast(tr("slideshow.started", seconds=seconds))

    def _set_slideshow_seconds(self, seconds: int) -> None:
        """The time per photo, from the bar; also the default from now on."""
        self._settings.set("slideshow/seconds", seconds)
        timer = getattr(self, "_slideshow_timer", None)
        if timer is not None:
            timer.setInterval(seconds * 1000)  # an active timer restarts with it

    def _toggle_slideshow(self) -> bool:
        """Space in full screen (and the bar's button): pause or continue the
        slideshow, or start one on a photo; a video keeps Space for itself."""
        timer = getattr(self, "_slideshow_timer", None)
        bar = getattr(self._fs_window, "bar", None) if self._fs_window is not None else None
        if timer is not None and timer.isActive():
            timer.stop()
            if bar is not None:
                bar.set_playing(False)
            if self._fs_window is not None:
                self._fs_window.show_toast(tr("slideshow.paused"))
            return True
        if bar is not None and timer is not None:
            timer.start(self._settings.slideshow_seconds * 1000)
            bar.set_playing(True)
            return True
        if self._req_kind is PreviewKind.IMAGE:
            self.start_slideshow()
            return True
        return False

    def _slideshow_step(self) -> None:
        if self._fs_window is None or not self._slide(1):
            self._slideshow_timer.stop()
            bar = getattr(self._fs_window, "bar", None) if self._fs_window is not None else None
            if bar is not None:
                bar.set_playing(False)

    def _slideshow_skip_failed(self, node: TreeNode) -> None:
        """A photo in the slideshow that could not be shown: leave it out and
        go straight on."""
        if not self._slideshow_active():
            return
        self._slideshow_skip.add(node.path)
        timer = getattr(self, "_slideshow_timer", None)
        if timer is not None and timer.isActive():
            QTimer.singleShot(0, self._slideshow_step)

    def _exit_fullscreen(self, widget: QWidget) -> None:
        self._fs_window = None
        timer = getattr(self, "_slideshow_timer", None)
        if timer is not None:
            timer.stop()
        full_bleed = self._req_kind in (PreviewKind.IMAGE, PreviewKind.PDF)
        self._set_preview_widget(widget, full_bleed=full_bleed)

    def _show_file_info(self) -> None:
        current = self._selection.currentIndex()
        node = self._node_at(current) if current.isValid() else None
        if node is None or node.is_dir:
            return
        compressed = node.entry.compressed_size if node.entry is not None else None
        lines = [
            tr("info.name", value=node.name),
            tr("info.path", value=node.path),
            tr("info.type", value=category_label(category_of(node))),
            tr("info.size", value=format_size(node.size)),
        ]
        if compressed is not None:
            lines.append(tr("info.compressed", value=format_size(compressed)))
            lines.append(tr("info.ratio", value=format_ratio(node.size, compressed)))
        if node.modified is not None:
            lines.append(tr("info.modified", value=format_modified(node.modified)))
        details = getattr(self, "_details", [])
        if details:
            lines.append("")
            lines.extend(tr(key, value=value) for key, value in details)
        soft_dialog.message(self, tr("preview.file_info"), "\n".join(lines))

    def _preview_node(self, node: TreeNode, request_id: int) -> None:
        if self._backend is None or node.entry is None:
            return
        # Clear any lingering status from a previous preview (e.g. the temp-file
        # notice), so it never sticks around while showing a different file.
        self._set_status(tr("status.ready"))
        # First file opened in this folder -> warm the whole folder in one pass.
        self._warm_folder()
        kind = kind_for_name(node.name)

        # Small text in a writable, seek-friendly archive opens for editing,
        # loaded in full on the UI thread (zip reads are seek-based, so fast).
        # Slow backends (solid 7z) use the threaded path below instead, so a big
        # block decode shows the loading bar rather than freezing the window.
        if (
            kind is PreviewKind.TEXT
            and self._backend.writable
            and self._backend.fast_seek
            and not self._is_locked()
            and node.size <= _EDITOR_MAX
        ):
            self._open_editable_text(node)
            return

        if kind in (
            PreviewKind.VIDEO,
            PreviewKind.AUDIO,
            PreviewKind.PDF,
        ) and self._preview_streamed(node, kind, request_id):
            return

        too_big = kind is not PreviewKind.TEXT and node.size > self._media_size_limit(kind, node)
        from_disk = kind in (PreviewKind.PDF, PreviewKind.VIDEO, PreviewKind.AUDIO) and (
            self._temp.mode() == "disk"  # Always use temporary files
            or (too_big and self._temp.enabled())  # To disk when memory is tight
        )
        if from_disk:
            # Video/PDF from the ENCRYPTED temp store: streamed in (never held
            # whole in memory) unless the folder pass already put it there,
            # then read through a decrypting device - nothing raw on disk.
            self._req_node = node
            self._req_kind = kind
            self._clear_editor()
            if self._backend.spilled_blob(node.entry.path) is None:
                self._show_loading(tr("preview.spilling", name=node.name))
            else:
                self._show_loading(node.name)
            self._loader.submit_spill(
                request_id,
                self._backend,
                node.entry,
                self._temp,
                lambda rid=request_id: rid != self._req_id,
            )
            return
        if too_big:
            if kind is PreviewKind.IMAGE:
                self._slideshow_skip_failed(node)
            hint = "" if self._temp.enabled() else tr("preview.temp_hint")
            self._show_placeholder(
                tr("preview.too_big", name=node.name, size=format_size(node.size), hint=hint)
            )
            return

        # Everything else is read off the UI thread so the window never freezes.
        self._req_node = node
        self._req_kind = kind
        self._clear_editor()
        max_bytes = _TEXT_PREVIEW_BYTES if kind is PreviewKind.TEXT else None
        if kind is PreviewKind.TEXT and self._text_editable(node):
            max_bytes = None  # whole, so it can be edited (a 7z: read in the background)
        # Already in memory (the folder pass unpacked it, or it was read
        # before): show it now. Through the loader it would wait behind a read
        # still running for a file selected earlier.
        data = self._backend.peek_bytes(node.entry, max_bytes=max_bytes)
        if data is not None:
            self._on_preview_loaded(request_id, data)
            return
        self._show_loading(node.name)
        self._loader.submit(
            request_id,
            self._backend,
            node.entry,
            max_bytes,
            lambda rid=request_id: rid != self._req_id,
        )

    def _preview_streamed(self, node: TreeNode, kind: PreviewKind, request_id: int) -> bool:
        """Play a video (or open a PDF) straight from the archive when the
        format allows reading it at any offset (a 7z made with Store): it
        starts at once, whatever its size, and is never loaded whole into
        memory or written to disk. False when that is not possible."""
        assert self._backend is not None and node.entry is not None
        try:
            stream = self._backend.open_stream(node.entry)
        except EncryptedArchiveError:
            self._req_node = node
            self._req_kind = kind
            self._on_preview_failed(request_id, "encrypted")  # asks for the password
            return True
        except (ArchiveError, OSError):
            return False
        if stream is None:
            return False
        self._req_node = node
        self._req_kind = kind
        self._clear_editor()
        self._set_fullscreenable(kind in _MEDIA_KINDS)
        self._set_nav_enabled(True)
        device = ReaderDevice(stream, stream.size)
        widget = build_preview_widget_from_device(node.name, device)
        self._set_preview_widget(widget, full_bleed=kind is PreviewKind.PDF)
        # A grab reads the video through a second stream of its own.
        backend, entry = self._backend, node.entry
        self._bind_frame_grab(widget, node, lambda: backend.open_stream(entry))
        self._temp.clear_preview()  # a previously spilled preview is no longer shown
        return True

    def _archive_resources(self, node: TreeNode):  # noqa: ANN202 - (str) -> bytes | None
        """Reads the files a page refers to (stylesheets, images) from the same
        archive, relative to the page, in memory. Only what is cheap to read
        right now (zip, stored 7z, or already in the folder buffer): the page
        renders on the UI thread, and decoding a solid 7z block there would
        freeze the window. Never anything outside the archive."""
        backend = self._backend
        root = self._nav[0] if self._nav else None
        base = posixpath.dirname(node.path)

        def read(reference: str) -> bytes | None:
            if backend is None or root is None:
                return None
            reference = unquote(reference.split("#", 1)[0].split("?", 1)[0])
            if not reference or reference.startswith("/"):
                return None
            path = posixpath.normpath(posixpath.join(base, reference))
            if path == ".." or path.startswith("../"):
                return None  # outside the archive
            target = root
            for part in path.split("/"):
                target = target.children.get(part) if target is not None else None
            entry = target.entry if target is not None and not target.is_dir else None
            if entry is None or int(entry.size or 0) > _RESOURCE_MAX_BYTES:
                return None
            if not (
                backend.fast_seek or backend.can_stream(entry) or backend.has_buffered(entry.path)
            ):
                return None
            try:
                return backend.read_bytes(entry)
            except Exception:  # noqa: BLE001 - a missing resource is just not shown
                return None

        read.base = base  # type: ignore[attr-defined] - where the page lives (web_view)
        return read

    def _find_in_preview_or_folder(self) -> None:
        """Ctrl+F / Cmd+F: with the focus in a text preview, find in that file;
        otherwise filter the current folder."""
        widget = self._preview_layout.itemAt(0).widget() if self._preview_layout.count() else None
        focus = QApplication.focusWidget()
        open_find = getattr(widget, "open_find", None)
        if open_find is not None and focus is not None and widget.isAncestorOf(focus):
            open_find()
            return
        self._focus_search("folder")

    def _open_editable_text(self, node: TreeNode) -> None:
        assert self._backend is not None and node.entry is not None
        data = self._read_unlocking(node)
        if data is None:
            return

        if looks_binary(data):
            self._show_placeholder(tr("preview.binary", name=node.name))
            return

        if self._is_locked():
            # Reading it needed a password: keep it read-only (no save-back).
            decoded = decode_text(data, limit=None)
            self._clear_editor()
            self._set_fullscreenable(False)
            self._set_nav_enabled(True)
            widget, _edit = make_text_preview(
                node.name, decoded.text, editable=False, resources=self._archive_resources(node)
            )
            details_of(widget, file_details.text_details(decoded.text, decoded.encoding))
            self._set_preview_widget(widget)
            return
        self._show_editable_text(node, data)

    def _text_editable(self, node: TreeNode) -> bool:
        """Whether a text file opens for editing: a writable, unlocked
        archive and a file small enough to hold whole."""
        backend = self._backend
        return (
            backend is not None
            and backend.writable
            and not self._is_locked()
            and node.size <= _EDITOR_MAX
        )

    def _show_editable_text(self, node: TreeNode, data: bytes) -> None:
        """The text in an editor; changes are staged when the file is left
        and written on Save."""
        decoded = decode_text(data, limit=None)
        widget, editor = make_text_preview(
            node.name, decoded.text, editable=True, resources=self._archive_resources(node)
        )
        details_of(widget, file_details.text_details(decoded.text, decoded.encoding))
        self._set_fullscreenable(False)
        self._set_nav_enabled(True)
        self._set_preview_widget(widget)
        self._editor = editor
        self._editing_node = node
        self._edit_encoding = decoded.encoding
        editor.document().modificationChanged.connect(self._update_save_action)
        self._update_save_action()

    def _on_preview_loaded(self, request_id: int, data: bytes) -> None:
        if request_id != self._req_id or self._req_node is None:
            return
        node = self._req_node
        if self._req_kind is PreviewKind.TEXT:
            if looks_binary(data):
                self._show_placeholder(tr("preview.binary", name=node.name))
                return
            if self._text_editable(node) and len(data) == node.size:
                self._show_editable_text(node, data)
                self._temp.clear_preview()
                return
            decoded = decode_text(data)
            text = decoded.text
            if node.size > len(data):
                text += tr("preview.text_partial")
            self._set_fullscreenable(False)
            self._set_nav_enabled(True)
            widget, _edit = make_text_preview(
                node.name, text, editable=False, resources=self._archive_resources(node)
            )
            details_of(
                widget,
                file_details.text_details(
                    decoded.text, decoded.encoding, partial=node.size > len(data)
                ),
            )
            self._set_preview_widget(widget)
        else:
            full_bleed = self._req_kind in (PreviewKind.IMAGE, PreviewKind.PDF)
            self._set_fullscreenable(self._req_kind in _MEDIA_KINDS)
            self._set_nav_enabled(True)
            with describing(node.path):  # a Qt warning then names the file
                widget = build_preview_widget(node.name, data)
            self._set_preview_widget(widget, full_bleed=full_bleed)
            self._bind_frame_grab(widget, node)
            if self._req_kind is PreviewKind.IMAGE and not hasattr(widget, "_zx_image_view"):
                self._slideshow_skip_failed(node)
        # This in-memory preview replaces any previously spilled one; drop its
        # temp file now that the old widget has released it.
        self._temp.clear_preview()

    def _on_spill_progress(self, request_id: int, done: int, total: int) -> None:
        if request_id != self._req_id:
            return
        if total > 0:
            self._set_status(tr("status.spilling", percent=done * 100 // total))

    def _on_preview_spilled(self, request_id: int, blob: object) -> None:
        if request_id != self._req_id or self._req_node is None:
            return
        node = self._req_node
        full_bleed = self._req_kind in (PreviewKind.IMAGE, PreviewKind.PDF)
        self._set_fullscreenable(self._req_kind in _MEDIA_KINDS)
        self._set_nav_enabled(True)
        device = EncryptedBlobDevice(self._temp.store, blob)
        widget = build_preview_widget_from_device(node.name, device)
        self._set_preview_widget(widget, full_bleed=full_bleed)
        store = self._temp.store
        self._bind_frame_grab(widget, node, lambda: store.open(blob))
        # Make it visible where this preview comes from. Stays until the next
        # selection (which resets the status in _preview_node).
        self._set_status(tr("status.shown_from_temp"))

    def _on_preview_failed(self, request_id: int, reason: str) -> None:
        if request_id != self._req_id or self._req_node is None:
            return
        node = self._req_node
        if reason == "encrypted":
            pw = self._prompt_password(tr("password.prompt", name=node.name))
            if pw is None:
                self._show_placeholder(tr("preview.encrypted_no_password", name=node.name))
                return
            if self._backend is not None:
                self._backend.set_password(pw)
            self._archive_encrypted = True
            self._update_lock()
            self._req_id += 1
            self._preview_node(node, self._req_id)
        else:
            self._show_placeholder(tr("preview.read_failed", name=node.name, error=reason))

    def _on_thumbnail_ready(self, _path: str = "") -> None:
        # A thumbnail finished decoding, or a folder pass finished; repaint the
        # grids so new thumbnails show and pending ones are re-requested. On a
        # big folder results arrive by the hundred per second, and each repaint
        # runs the (Python) tile painter for every visible tile, so repaints are
        # coalesced to ~25 per second instead of one per thumbnail.
        timer = getattr(self, "_thumb_repaint_timer", None)
        if timer is None:
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.setInterval(40)
            timer.timeout.connect(self._repaint_grids)
            self._thumb_repaint_timer = timer
        if not timer.isActive():
            timer.start()

    def _repaint_grids(self) -> None:
        for view in (self._grid,):
            if view.isVisible():
                view.viewport().update()
