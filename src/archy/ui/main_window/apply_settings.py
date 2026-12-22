from __future__ import annotations

from archy.core import memory
from archy.ui import theme
from archy.ui.settings_dialog import open_settings


class SettingsMixin:
    """Opens the settings screen and applies changes live.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    # ------------------------------------------------------------ settings
    def open_settings_dialog(self) -> None:
        if open_settings(
            self,
            self._settings,
            on_prune=self._temp.prune,
            on_check_updates=self.check_for_updates_now,
        ):
            self._apply_settings()

    def _apply_settings(self) -> None:
        # Resources and temp-file mode: all live. Caches and threads resize now;
        # the folder buffer follows from the next folder pass.
        memory.configure(self._settings.limits())
        self._thumbs.apply_limits()
        if self._backend is not None:
            self._backend.apply_limits()
            self._temp.configure_backend(self._backend)
        self._apply_appearance()
        self._apply_accent()
        self._apply_density()
        self._apply_preview_fill()
        # The start view applies on the next open; reflect it now too when an
        # archive is open and we are not showing search results.
        if self._backend is not None and not self._searching:
            index = self._settings.start_view
            self._view_group.button(index).setChecked(True)
            self._switch_view(index)

    def _on_system_scheme(self, *_args: object) -> None:
        if self._settings.appearance == "system":
            self._apply_appearance()

    def _apply_appearance(self) -> None:
        """Light, dark or the system's choice, live. What paints its own
        colours (tiles, the text preview) is redrawn; icons re-tint by
        themselves."""
        if not theme.set_appearance(self._settings.appearance):
            return
        for view in (self._grid, self._large, self._compact, self._table):
            view.viewport().update()
        self._repreview_for_theme()

    def _repreview_for_theme(self) -> None:
        """Build the shown preview again, so a highlighted text or a page in
        the app's colours follows the new appearance. An open editor with
        unsaved typing is kept as it is."""
        if self._editor is not None and self._editor.document().isModified():
            return
        index = self._selection.currentIndex()
        node = self._node_at(index) if index.isValid() else None
        if node is None or node.is_dir or self._backend is None:
            return
        from archy.services.preview import PreviewKind, kind_for_name

        if kind_for_name(node.name) not in (PreviewKind.TEXT, PreviewKind.OFFICE):
            return  # photos, video and PDF draw the same in both appearances
        self._req_id += 1
        self._preview_node(node, self._req_id)

    def _apply_accent(self) -> None:
        """Re-theme the app with the chosen accent pair. QSS-driven surfaces,
        the palette and the tile painters update live; rebuild the few
        accent-tinted icons that were created once at construction."""
        theme.set_accent(self._settings.accent, self._settings.accent2)
        theme.refresh_app()
        self._save_button.setIcon(theme.symbol_icon("download", 18, theme.ACCENT_ON))
        if hasattr(self, "_archive_icon"):
            self._archive_icon.setPixmap(
                theme.symbol_icon("folder_zip", 18, theme.ACCENT).pixmap(18, 18)
            )
        for view in (self._grid, self._large, self._compact, self._table):
            view.viewport().update()

    def _apply_density(self) -> None:
        compact = self._settings.compact_density
        for view in (self._grid, self._large):
            view.itemDelegate().set_compact(compact)
            view.fit_tiles()
            view.scheduleDelayedItemsLayout()
        row_h = 24 if compact else 28
        self._table.verticalHeader().setDefaultSectionSize(row_h)
        self._compact.setSpacing(0 if compact else 1)

    def _apply_preview_fill(self) -> None:
        view = self._current_image_view()
        if view is not None:
            view.set_fill_mode(self._settings.preview_fill)
