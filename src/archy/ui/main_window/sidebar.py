from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QSizePolicy,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from archy.i18n import tr
from archy.ui import theme
from archy.ui.main_window.constants import _CATEGORIES
from archy.ui.widgets import ElidedLabel, IconLabel

# How many recently opened archives the sidebar lists.
_RECENT_SHOWN = 6


class SidebarMixin:
    """Builds the sidebar: the open archive, what to show, recent archives.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    # ------------------------------------------------------------- sidebar
    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame()
        sidebar.setObjectName("archiveSidebar")
        sidebar.setMinimumWidth(180)
        sidebar.setMaximumWidth(300)
        col = QVBoxLayout(sidebar)
        col.setContentsMargins(8, 6, 8, 10)
        col.setSpacing(0)

        col.addWidget(self._build_archive_section())
        col.addWidget(self._build_show_section())
        col.addWidget(self._build_recent_section())
        col.addStretch(1)
        return sidebar

    @staticmethod
    def _section_title(text: str) -> QLabel:
        title = QLabel(text)
        title.setObjectName("sidebarTitle")
        return title

    # ------------------------------------------------------- the archive
    def _build_archive_section(self) -> QWidget:
        """The open archive: its name with the edit lock, a dot for unsaved
        changes and a button to close it; below, how many items and how big."""
        section = QFrame()
        section.setObjectName("sidebarArchive")
        col = QVBoxLayout(section)
        col.setContentsMargins(0, 0, 0, 6)
        col.setSpacing(0)
        col.addWidget(self._section_title(tr("sidebar.archive")))

        row = QFrame()
        row.setObjectName("archiveRow")
        line = QHBoxLayout(row)
        line.setContentsMargins(8, 4, 4, 4)
        line.setSpacing(8)
        self._archive_icon = IconLabel("archive", 18, theme.ACCENT_TEXT)
        texts = QVBoxLayout()
        texts.setContentsMargins(0, 0, 0, 0)
        texts.setSpacing(1)
        name_line = QHBoxLayout()
        name_line.setContentsMargins(0, 0, 0, 0)
        name_line.setSpacing(6)
        self._archive_name_label = ElidedLabel("", Qt.TextElideMode.ElideMiddle)
        self._archive_name_label.setObjectName("archiveName")
        # Unsaved changes (Save is in the toolbar; the path says "Edited").
        self._dirty_dot = QLabel("\u25cf")
        self._dirty_dot.setObjectName("dirtyDot")
        self._dirty_dot.setToolTip(tr("sidebar.unsaved"))
        self._dirty_dot.hide()
        name_line.addWidget(self._archive_name_label, stretch=1)
        name_line.addWidget(self._dirty_dot)
        meta = QHBoxLayout()
        meta.setContentsMargins(0, 0, 0, 0)
        meta.setSpacing(4)
        self._summary_items = QLabel(tr("count.items", count=0))
        self._summary_items.setObjectName("summaryValue")
        dot = QLabel("\u00b7")
        dot.setObjectName("summaryValue")
        self._summary_size = QLabel("0 B")
        self._summary_size.setObjectName("summaryValue")
        meta.addWidget(self._summary_items)
        meta.addWidget(dot)
        meta.addWidget(self._summary_size)
        meta.addStretch(1)
        texts.addLayout(name_line)
        texts.addLayout(meta)

        # The edit lock (see locking.py): shown for archives Archy only reads,
        # with a tooltip that says why and, where possible, how to unlock.
        self._lock_button = QToolButton()
        self._lock_button.setObjectName("archiveLock")
        self._lock_button.setIconSize(QSize(16, 16))
        self._lock_button.setAutoRaise(True)
        self._lock_button.clicked.connect(self._on_lock_clicked)
        self._lock_button.hide()

        self._archive_close = QToolButton()
        self._archive_close.setObjectName("archiveClose")
        self._archive_close.setIcon(theme.symbol_icon("x", 14, theme.TEXT_SECONDARY))
        self._archive_close.setIconSize(QSize(14, 14))
        self._archive_close.setToolTip(tr("crumb.close_tip"))
        self._archive_close.clicked.connect(self.close_archive)

        line.addWidget(self._archive_icon, alignment=Qt.AlignmentFlag.AlignTop)
        line.addLayout(texts, stretch=1)
        line.addWidget(self._lock_button, alignment=Qt.AlignmentFlag.AlignVCenter)
        line.addWidget(self._archive_close, alignment=Qt.AlignmentFlag.AlignVCenter)
        col.addWidget(row)

        section.hide()
        self._archive_chip = section
        return section

    # --------------------------------------------------------- what to show
    def _build_show_section(self) -> QWidget:
        section = QWidget()
        self._show_section = section  # hidden while no archive is open
        col = QVBoxLayout(section)
        col.setContentsMargins(0, 0, 0, 6)
        col.setSpacing(1)
        col.addWidget(self._section_title(tr("sidebar.show")))
        self._category_group = QButtonGroup(self)
        self._category_group.setExclusive(True)
        self._cat_buttons: dict[str, tuple[QToolButton, QLabel]] = {}
        self._cat_icons: dict[str, tuple[IconLabel, str]] = {}
        for key, icon_name in _CATEGORIES:
            button, count = self._make_category_item(icon_name, tr(f"category.{key}"), key)
            self._category_group.addButton(button)
            self._cat_buttons[key] = (button, count)
            col.addWidget(button)
        self._cat_buttons["all"][0].setChecked(True)
        self._refresh_category_styles("all")
        return section

    def _make_category_item(
        self, icon_name: str, label: str, key: str
    ) -> tuple[QToolButton, QLabel]:
        button = QToolButton()
        button.setObjectName("folderItem")
        button.setCheckable(True)
        button.setAutoRaise(True)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setMinimumHeight(28)
        button.clicked.connect(lambda _c=False, k=key: self._on_category_selected(k))

        lay = QHBoxLayout(button)
        lay.setContentsMargins(8, 0, 8, 0)
        lay.setSpacing(8)
        icon = IconLabel(icon_name, 18, theme.TEXT_SECONDARY)
        self._cat_icons[key] = (icon, icon_name)
        text = QLabel(label)
        text.setObjectName("folderLabel")
        count = QLabel("")
        count.setObjectName("folderCount")
        # Let clicks fall through the child labels to the button itself.
        for child in (icon, text, count):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(icon)
        lay.addWidget(text, stretch=1)
        lay.addWidget(count)
        return button, count

    def _refresh_category_styles(self, selected_key: str) -> None:
        """The chosen kind: its icon in the accent colour, its count in the
        text colour (the others stay grey), like the Finder's sidebar."""
        for key, (icon_label, icon_name) in self._cat_icons.items():
            active = key == selected_key
            icon_label.set_icon(icon_name, theme.ACCENT_TEXT if active else theme.TEXT_SECONDARY)
        for key, (_button, count) in self._cat_buttons.items():
            count.setProperty("active", key == selected_key)
            count.style().unpolish(count)
            count.style().polish(count)

    def _on_category_selected(self, key: str) -> None:
        self._proxy.set_category(key)
        self._refresh_category_styles(key)

    # ---------------------------------------------------- recent archives
    def _build_recent_section(self) -> QWidget:
        section = QWidget()
        col = QVBoxLayout(section)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(1)
        head = QHBoxLayout()
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(0)
        head.addWidget(self._section_title(tr("sidebar.recent")), stretch=1)
        # Open another archive (also Ctrl+O, the menu, or dropping a file).
        self._open_button = QToolButton()
        self._open_button.setObjectName("sidebarOpen")
        self._open_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self._open_button.setIcon(theme.symbol_icon("plus", 14, theme.ACCENT_TEXT))
        self._open_button.setIconSize(QSize(14, 14))
        self._open_button.setText(tr("header.open"))
        self._open_button.setToolTip(tr("sidebar.open_tip"))
        self._open_button.clicked.connect(self.open_archive_dialog)
        head.addWidget(self._open_button, alignment=Qt.AlignmentFlag.AlignBottom)
        col.addLayout(head)
        self._recent_list = QVBoxLayout()
        self._recent_list.setContentsMargins(0, 0, 0, 0)
        self._recent_list.setSpacing(1)
        col.addLayout(self._recent_list)
        self._recent_section = section
        self._rebuild_recent()
        return section

    def _remember_recent(self, path: Path) -> None:
        """Put ``path`` at the top of the recent archives (when allowed)."""
        self._settings.add_recent(str(path))
        self._rebuild_recent()

    def _rebuild_recent(self) -> None:
        while self._recent_list.count():
            item = self._recent_list.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        current = getattr(self, "_archive_path", None)
        shown = 0
        for value in self._settings.recent_archives:
            path = Path(value)
            if current is not None and path == current:
                continue  # already open (it is the Archive section)
            if not path.is_file():
                continue  # moved or deleted since; it stays out of the list
            self._recent_list.addWidget(self._recent_item(path))
            shown += 1
            if shown >= _RECENT_SHOWN:
                break

    def _recent_menu(self, button: QToolButton, path: Path, pos) -> None:  # noqa: ANN001
        """Right-click on a recent archive: take it off the list, or all."""
        menu = QMenu(button)
        menu.addAction(tr("recent.remove"), lambda: self._forget_recent(path))
        menu.addAction(tr("recent.clear"), lambda: self._forget_recent(None))
        menu.exec(button.mapToGlobal(pos))

    def _forget_recent(self, path: Path | None) -> None:
        """Remove ``path`` from the recent archives, or every one (None). The
        archives themselves stay where they are."""
        if path is None:
            self._settings.clear_recent()
        else:
            self._settings.remove_recent(str(path))
        QTimer.singleShot(0, self._rebuild_recent)  # not under the open menu's button

    def _recent_item(self, path: Path) -> QToolButton:
        button = QToolButton()
        button.setObjectName("recentItem")
        button.setAutoRaise(True)
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setMinimumHeight(28)
        button.setToolTip(str(path))
        button.clicked.connect(lambda _c=False, p=path: self.open_archive(p))
        button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        button.customContextMenuRequested.connect(
            lambda pos, b=button, p=path: self._recent_menu(b, p, pos)
        )
        lay = QHBoxLayout(button)
        lay.setContentsMargins(8, 0, 8, 0)
        lay.setSpacing(8)
        icon = IconLabel("archive", 18, theme.TEXT_SECONDARY)
        name = ElidedLabel(path.name, Qt.TextElideMode.ElideMiddle)
        name.setObjectName("folderLabel")
        name.setToolTip("")
        for child in (icon, name):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        lay.addWidget(icon)
        lay.addWidget(name, stretch=1)
        return button
