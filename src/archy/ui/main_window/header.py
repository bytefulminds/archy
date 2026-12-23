from __future__ import annotations

import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QSizePolicy,
    QToolButton,
    QWidget,
)

from archy.i18n import tr
from archy.ui import theme
from archy.ui.main_window.chrome import (
    DragBar as _DragBar,
)
from archy.ui.widgets import ProgressRing

# The window's one toolbar, in the title bar (macOS: right of the traffic
# lights; Windows and Linux: with the window buttons at the right). From left
# to right: sidebar on/off, back and forward, the path (the window's title),
# the views, sorting, Save (only with unsaved changes), Extract (the one
# primary button), the preview on/off, search, and a menu with the rest.

MAC = sys.platform == "darwin"
# Room for the macOS traffic lights (drawn by the system over the toolbar):
# where they end plus a gap, as in Finder. Measured once the window is shown
# (mac_titlebar.lights_end); this is the fallback for the unified title bar.
_MAC_LIGHTS = 96
_MAC_LIGHTS_GAP = 18
# The window buttons on Windows and Linux: as wide as Windows draws them.
_WIN_BUTTON_W = 46
# The search field, and the window widths below which it folds into a button
# and Save and Extract lose their labels.
_SEARCH_W = 210
_FOLD_SEARCH_BELOW = 1080
_ICONS_ONLY_BELOW = 900


class HeaderMixin:
    """Builds the toolbar that is also the title bar.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    # ------------------------------------------------------------- toolbar
    def _build_header(self) -> QWidget:
        header = _DragBar(self._toggle_max_restore)
        header.setObjectName("windowHeader")
        row = QHBoxLayout(header)
        row.setContentsMargins(_MAC_LIGHTS if MAC else 10, 0, 8 if MAC else 0, 0)
        row.setSpacing(4)
        self._header_row = row

        self._sidebar_toggle = self._tool_button(
            "sidebar", tr("toolbar.sidebar"), self.toggle_sidebar, checkable=True
        )
        self._sidebar_toggle.setChecked(True)
        row.addWidget(self._sidebar_toggle)
        row.addSpacing(4)

        # Back and forward through the folders visited (also the mouse buttons
        # and Alt+Left/Right, Cmd+[ and Cmd+] on macOS).
        self._back_button = self._tool_button("chevron_left", tr("nav.back"), self.go_back)
        self._forward_button = self._tool_button(
            "chevron_right", tr("nav.forward"), self.go_forward
        )
        for button in (self._back_button, self._forward_button):
            button.setObjectName("navButton")
            button.setEnabled(False)
            row.addWidget(button)
        row.addSpacing(6)

        # The path: the archive and the folders down to the current one; it is
        # the window's title. Filled in by navigation._rebuild_breadcrumb.
        self._breadcrumb = QFrame()
        self._breadcrumb.setObjectName("breadcrumb")
        self._breadcrumb.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._breadcrumb.setMinimumWidth(80)
        self._breadcrumb_layout = QHBoxLayout(self._breadcrumb)
        self._breadcrumb_layout.setContentsMargins(0, 0, 0, 0)
        self._breadcrumb_layout.setSpacing(2)
        row.addWidget(self._breadcrumb, stretch=1)
        # After the path while there are unsaved changes, as macOS does.
        self._edited_label = QLabel(tr("toolbar.edited"), self._breadcrumb)
        self._edited_label.setObjectName("editedTag")
        self._edited_label.hide()
        row.addSpacing(8)

        row.addWidget(self._build_view_switch())
        # In a narrow window the three views fold into one button with a menu.
        self._view_menu_button = self._tool_button("apps", tr("toolbar.views"), None)
        self._view_menu_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        view_menu = QMenu(self._view_menu_button)
        self._view_menu_actions: list[QAction] = []
        view_group = QActionGroup(view_menu)
        for index, key in ((0, "view.list"), (1, "view.compact"), (2, "view.thumbnails")):
            action = QAction(tr(key), view_menu, checkable=True)
            action.triggered.connect(lambda _c=False, i=index: self._switch_view(i))
            view_group.addAction(action)
            view_menu.addAction(action)
            self._view_menu_actions.append(action)
        view_menu.aboutToShow.connect(self._sync_view_menu)
        self._view_menu_button.setMenu(view_menu)
        self._view_menu_button.hide()
        row.addWidget(self._view_menu_button)
        row.addWidget(self._build_sort_button())
        row.addSpacing(4)

        # Save: only with unsaved changes (the window title shows "Edited" too).
        self._save_button = QToolButton()
        self._save_button.setObjectName("toolbarButton")
        self._save_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._save_button.setIcon(theme.symbol_icon("check", 16, theme.TEXT_PRIMARY))
        self._save_button.setIconSize(QSize(16, 16))
        self._save_button.setText(tr("header.save"))
        self._save_button.setToolTip(tr("header.save_tip"))
        self._save_button.clicked.connect(self.save_archive)
        self._save_button.hide()
        self._save_button.setMinimumWidth(30)  # may lose its label in a narrow window
        row.addWidget(self._save_button)

        # Extract: the primary action. Its label says what it will do.
        self._extract_button = QToolButton()
        self._extract_button.setObjectName("toolbarPrimary")
        self._extract_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._extract_button.setIcon(theme.symbol_icon("download", 16, theme.ACCENT_ON))
        self._extract_button.setIconSize(QSize(16, 16))
        self._extract_button.clicked.connect(self._on_extract_button)
        self._extract_button.setMinimumWidth(30)
        row.addWidget(self._extract_button)
        # How far an extraction is (hidden when none runs); a click shows the
        # details, and when done the files (extract.py).
        self._extract_ring = ProgressRing()
        self._extract_ring.clicked.connect(self._on_extract_ring)
        self._extract_ring.hide()
        row.addWidget(self._extract_ring)
        self._update_extract_button()

        self._preview_toggle = self._tool_button(
            "inspector", tr("toolbar.preview"), self.toggle_preview, checkable=True
        )
        self._preview_toggle.setChecked(True)
        row.addWidget(self._preview_toggle)
        row.addSpacing(2)

        row.addWidget(self._build_search_box())
        # In a narrow window the field folds into this button (see
        # _fit_toolbar); Ctrl+F and a click unfold it.
        self._search_button = self._tool_button("search", tr("header.search"), self._unfold_search)
        self._search_button.hide()
        row.addWidget(self._search_button)

        self._more_button = self._tool_button("dots_circle", tr("toolbar.more"), None)
        self._more_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self._more_menu = QMenu(self._more_button)
        self._more_menu.aboutToShow.connect(self._fill_more_menu)
        self._more_button.setMenu(self._more_menu)
        row.addWidget(self._more_button)

        # Window buttons (macOS draws its own traffic lights).
        self._min_button = self._window_control("min", tr("window.minimize"), self.showMinimized)
        self._max_button = self._window_control(
            "max", tr("window.maximize"), self._toggle_max_restore
        )
        self._close_button = self._window_control(
            "close", tr("window.close"), self.close, close=True
        )
        if not MAC:
            row.addSpacing(6)
            for button in (self._min_button, self._max_button, self._close_button):
                row.addWidget(button)
        return header

    def _fit_traffic_lights(self) -> None:
        """Start the toolbar a Finder-like gap after the traffic lights."""
        from archy.ui import mac_titlebar

        end = mac_titlebar.lights_end(int(self.winId()))
        left = max(_MAC_LIGHTS, end + _MAC_LIGHTS_GAP) if end is not None else _MAC_LIGHTS
        margins = self._header_row.contentsMargins()
        if margins.left() != left:
            margins.setLeft(left)
            self._header_row.setContentsMargins(margins)

    def _tool_button(self, icon: str, tip: str, slot, *, checkable: bool = False) -> QToolButton:  # noqa: ANN001
        button = QToolButton()
        button.setObjectName("toolbarIcon")
        button.setIcon(theme.symbol_icon(icon, 18, theme.TEXT_SECONDARY))
        button.setIconSize(QSize(18, 18))
        button.setToolTip(tip)
        button.setCheckable(checkable)
        if slot is not None:
            button.clicked.connect(lambda _checked=False: slot())
        return button

    def _build_view_switch(self) -> QWidget:
        """List, compact or thumbnails, as one segmented control; the size of
        the thumbnails is the slider in the status bar."""
        switch = QFrame()
        switch.setObjectName("viewSwitch")
        switch.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(switch)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(2)
        self._view_group = QButtonGroup(self)
        self._view_group.setExclusive(True)
        for icon, index, key in (
            ("view_list", 0, "view.list"),
            ("view_headline", 1, "view.compact"),
            ("apps", 2, "view.thumbnails"),
        ):
            button = QToolButton()
            button.setObjectName("viewButton")
            button.setCheckable(True)
            button.setIcon(theme.symbol_icon(icon, 16, theme.TEXT_SECONDARY))
            button.setIconSize(QSize(16, 16))
            button.setToolTip(tr(key))
            button.clicked.connect(lambda _c=False, i=index: self._switch_view(i))
            self._view_group.addButton(button, index)
            layout.addWidget(button)
        self._view_group.button(2).setChecked(True)
        self._view_switch = switch
        return switch

    def _build_search_box(self) -> QWidget:
        box = QFrame()
        box.setObjectName("headerSearch")
        # Narrower before it folds away, so it never holds the window wide.
        box.setMinimumWidth(120)
        box.setMaximumWidth(_SEARCH_W)
        box.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed)
        layout = QHBoxLayout(box)
        layout.setContentsMargins(2, 0, 6, 0)
        layout.setSpacing(2)
        # The magnifier chooses where to search: the whole archive (the default,
        # Ctrl+Shift+F) or just this folder (Ctrl+F).
        scope = QToolButton()
        scope.setObjectName("searchScope")
        scope.setIcon(theme.symbol_icon("search", 15, theme.TEXT_SECONDARY))
        scope.setIconSize(QSize(15, 15))
        scope.setToolTip(tr("toolbar.search_scope"))
        scope.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(scope)
        group = QActionGroup(menu)
        self._scope_actions: dict[str, QAction] = {}
        for value, key, keys in (
            ("archive", "action.find_archive", QKeySequence("Ctrl+Shift+F")),
            ("subtree", "action.find_subtree", None),
            ("folder", "action.find_folder", QKeySequence(QKeySequence.StandardKey.Find)),
        ):
            # The shortcut itself belongs to the window's actions (actions.py);
            # here it is only shown, after a tab, as menus do.
            text = tr(key)
            if keys is not None:
                text += "\t" + keys.toString(QKeySequence.SequenceFormat.NativeText)
            action = QAction(text, menu, checkable=True)
            action.triggered.connect(lambda _c=False, v=value: self._focus_search(v))
            group.addAction(action)
            menu.addAction(action)
            self._scope_actions[value] = action
        self._scope_actions["archive"].setChecked(True)
        scope.setMenu(menu)
        self._search = QLineEdit()
        self._search.setObjectName("searchField")
        self._search.setPlaceholderText(tr("header.search"))
        self._search.setClearButtonEnabled(True)
        self._search.textChanged.connect(self._on_search_text)
        self._search.textChanged.connect(lambda _t: self._update_counts())
        layout.addWidget(scope)
        layout.addWidget(self._search, stretch=1)
        self._search.installEventFilter(self._search_folder_watch())
        self._search_box = box
        return box

    # ----------------------------------------------------- narrow windows
    def _fit_toolbar(self) -> None:
        """Keep the toolbar usable in a narrow window: first the search field
        folds into a button, then Save and Extract show only their icon (the
        label is the tooltip). The path folds by itself (navigation.py)."""
        if not hasattr(self, "_search_box"):
            return
        width = self.width()
        has_archive = self._backend is not None
        narrow = width < _ICONS_ONLY_BELOW
        self._view_switch.setVisible(has_archive and not narrow)
        self._view_menu_button.setVisible(has_archive and narrow)
        fold = width < _FOLD_SEARCH_BELOW and not self._search_unfolded()
        self._search_box.setVisible(has_archive and not fold)
        self._search_button.setVisible(has_archive and fold)
        style = (
            Qt.ToolButtonStyle.ToolButtonIconOnly
            if width < _ICONS_ONLY_BELOW
            else Qt.ToolButtonStyle.ToolButtonTextBesideIcon
        )
        for button in (self._save_button, self._extract_button):
            if button.toolButtonStyle() != style:
                button.setToolButtonStyle(style)

    def _sync_view_menu(self) -> None:
        current = self._views.currentIndex()
        for index, action in enumerate(self._view_menu_actions):
            action.setChecked(index == current)

    def _search_unfolded(self) -> bool:
        """The field stays open while it has focus or text."""
        return self._search.hasFocus() or bool(self._search.text())

    def _unfold_search(self) -> None:
        self._search_box.show()
        self._search_button.hide()
        self._search.setFocus()

    def _search_folder_watch(self):  # noqa: ANN202 - QObject
        """Folds the field back when it loses focus while empty."""
        from PySide6.QtCore import QEvent, QObject, QTimer

        window = self

        class _Watch(QObject):
            def eventFilter(self, _obj, event) -> bool:  # noqa: ANN001, N802
                if event.type() == QEvent.Type.FocusOut:
                    QTimer.singleShot(0, window._fit_toolbar)
                return False

        self._search_watch = _Watch(self)
        return self._search_watch

    def _fill_more_menu(self) -> None:
        """The rest of the actions, built when the menu opens so each one
        shows whether it can be used now."""
        menu = self._more_menu
        menu.clear()
        menu.addAction(self._open_action)
        menu.addAction(self._close_action)
        menu.addSeparator()
        menu.addAction(self._add_action)
        menu.addAction(self._new_folder_action)
        if self._backend is not None and not self._lock_button.isHidden():
            # A short label of its own: the lock's tooltip is rich text with
            # the whole explanation, far too long for a menu.
            from archy.ui.main_window.locking import FIXED, LOCKED

            state = self._lock_state()[0]
            if state == FIXED:
                lock = menu.addAction(tr("lock.menu_fixed"))
                lock.setEnabled(False)
            else:
                lock = menu.addAction(
                    tr("lock.menu_unlock") if state == LOCKED else tr("lock.menu_lock")
                )
                lock.triggered.connect(self._on_lock_clicked)
        menu.addSeparator()
        look = menu.addAction(tr("quicklook.menu"))
        look.setEnabled(self._quick_look_possible())
        look.triggered.connect(self.open_quick_look)
        menu.addAction(self._slideshow_action)
        menu.addAction(self._fullscreen_action)
        menu.addAction(self._refresh_action)
        menu.addSeparator()
        menu.addAction(self._settings_action)
        menu.addAction(self._shortcuts_action)

    # ----------------------------------------------------- extract button
    def _update_extract_button(self) -> None:
        """ "Extract all" with nothing selected, "Extract" for one item,
        "Extract 3 items" for more, so the button says what it will do."""
        button = getattr(self, "_extract_button", None)
        if button is None:
            return
        count = len(self._selected_nodes()) if self._backend is not None else 0
        if count == 0:
            text = tr("toolbar.extract_all")
        elif count == 1:
            text = tr("toolbar.extract")
        else:
            text = tr("toolbar.extract_n", count=count)
        button.setText(text)
        button.setToolTip(
            tr("toolbar.extract_tip_all") if count == 0 else tr("toolbar.extract_tip")
        )
        button.setEnabled(self._backend is not None and not getattr(self, "_extracting", False))

    def _set_primary_button(self, primary: QToolButton) -> None:
        """One primary button in the toolbar: Save while there are unsaved
        changes (so they are not lost), Extract otherwise."""
        for button, icon in ((self._save_button, "check"), (self._extract_button, "download")):
            name = "toolbarPrimary" if button is primary else "toolbarButton"
            if button.objectName() == name:
                continue
            button.setObjectName(name)
            color = theme.ACCENT_ON if button is primary else theme.TEXT_PRIMARY
            button.setIcon(theme.symbol_icon(icon, 16, color))
            button.style().unpolish(button)
            button.style().polish(button)

    def _on_extract_button(self) -> None:
        if self._selected_nodes():
            self.extract_selected()
        else:
            self.extract_all()

    # ----------------------------------------------------- panels on/off
    def toggle_sidebar(self) -> None:
        self._sidebar_wanted = not self._sidebar_wanted
        self._sidebar_toggle.setChecked(self._sidebar_wanted)
        self._apply_responsive()

    def toggle_preview(self) -> None:
        self._preview_wanted = not self._preview_wanted
        self._preview_toggle.setChecked(self._preview_wanted)
        self._apply_responsive()

    # ----------------------------------------------------- window buttons
    _WIN_ICON = {"min": "minus", "max": "square", "restore": "restore", "close": "x"}

    def _window_control(self, kind, tip, slot, *, close=False) -> QToolButton:  # noqa: ANN001
        button = QToolButton()
        button.setObjectName("winClose" if close else "winCtl")
        button.setAutoRaise(True)
        button.setIcon(theme.symbol_icon(self._WIN_ICON[kind], 14, theme.TEXT_SECONDARY))
        button.setIconSize(QSize(14, 14))
        button.setFixedWidth(_WIN_BUTTON_W)
        button.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        button.setToolTip(tip)
        button.clicked.connect(slot)
        return button

    def _toggle_max_restore(self) -> None:
        if self.isMaximized():
            self.showNormal()
            self._max_button.setIcon(theme.symbol_icon("square", 14, theme.TEXT_SECONDARY))
            self._max_button.setToolTip(tr("window.maximize"))
        else:
            self.showMaximized()
            self._max_button.setIcon(theme.symbol_icon("restore", 14, theme.TEXT_SECONDARY))
            self._max_button.setToolTip(tr("window.restore"))
