from __future__ import annotations

import time

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QProgressBar

from archy.core.tree import TreeNode, iter_file_entries
from archy.i18n import tr
from archy.services.formatting import format_size
from archy.ui import soft_dialog
from archy.ui.extract_dialog import ExtractProgressDialog
from archy.ui.main_window.extract_sheet import ExtractSheet


def _status_label():  # noqa: ANN202 - ElidedLabel
    """A progress text in the status bar: shortened rather than drawn over
    its neighbours in a narrow window."""
    from PySide6.QtCore import Qt

    from archy.ui.widgets import ElidedLabel

    label = ElidedLabel("", Qt.TextElideMode.ElideRight)
    label.setMinimumWidth(0)
    return label


def _shrinkable(bar, width: int) -> None:  # noqa: ANN001 - QProgressBar
    """A progress bar of ``width`` that may get narrower (down to a third)."""
    bar.setMaximumWidth(width)
    bar.setMinimumWidth(max(36, width // 3))


class ExtractMixin:
    """Extraction and prefetch progress.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    # ------------------------------------------------------------- extract
    def _build_progress_widgets(self) -> None:
        # An extraction shows as the ring in the toolbar (header.py); its
        # details are the extraction window, opened from the ring.
        self._extract_dialog = None
        self._extract_sheet = None
        self._extract_reveal = False
        self._ring_timer = QTimer(self)
        self._ring_timer.setSingleShot(True)
        self._ring_timer.timeout.connect(self._extract_ring.hide)

        # Separate, non-cancellable progress for the whole-folder prefetch, so a
        # slow solid-7z folder load shows "file X of N" instead of nothing.
        self._prefetch_label = _status_label()
        self._prefetch_bar = QProgressBar()
        _shrinkable(self._prefetch_bar, 110)
        self._prefetch_bar.setTextVisible(False)
        self._prefetch_files = (0, 0)  # files decoded, files in the pass
        self._prefetch_bytes: tuple[int, int] | None = None  # compressed bytes read
        self._prefetch_since = 0.0

        # Thumbnail progress for the current folder, so a slow grid fill is
        # visible too. Shown only while the folder prefetch bar is not (one
        # indicator at a time keeps the strip calm).
        self._thumb_label = _status_label()
        self._thumb_bar = QProgressBar()
        _shrinkable(self._thumb_bar, 120)
        self._thumb_bar.setTextVisible(False)
        self._thumb_state = (0, 0)

        # All live in the custom bottom status strip, right-aligned.
        for widget in (
            self._thumb_label,
            self._thumb_bar,
            self._prefetch_label,
            self._prefetch_bar,
        ):
            self._status_row.addWidget(widget)
            widget.hide()

    def _on_prefetch_started(self, total: int) -> None:
        # The pass makes the thumbnails from here on; tiles wait for it.
        self._thumbs.set_pass_active(True)
        if total <= 1:
            return  # a single file is not worth a folder-load indicator
        self._prefetch_files = (0, total)
        self._prefetch_bytes = None
        self._prefetch_since = time.monotonic()
        self._prefetch_label.show()
        self._prefetch_bar.show()
        self._show_prefetch()
        self._update_thumb_indicator()

    def _on_prefetch_progress(self, done: int, total: int) -> None:
        # done counts files that are decoded AND (images) thumbnailed.
        if total <= 1:
            return
        self._prefetch_files = (done, total)
        if self._prefetch_bar.isHidden():
            self._prefetch_label.show()
            self._prefetch_bar.show()
            self._update_thumb_indicator()
        self._show_prefetch()

    def _on_prefetch_activity(self, done: int, total: int) -> None:
        """A heartbeat while the pass runs: the compressed bytes read so far
        when the backend can tell (a solid 7z), else just "still busy"."""
        if self._prefetch_bar.isHidden():
            return
        self._prefetch_bytes = (done, total) if total > 0 else None
        self._show_prefetch()

    def _show_prefetch(self) -> None:
        """Bar and text of the folder pass. A big solid 7z can decode for
        minutes before the first file of the folder comes out: the bar then
        follows the bytes read, or moves as a busy bar, and the text says how
        far it got or how long it has been busy - never a frozen "0 / N"."""
        done, total = self._prefetch_files
        text = tr("progress.folder_loading", done=done, total=total)
        detail = ""
        if self._prefetch_bytes is not None:
            read, size = self._prefetch_bytes
            self._prefetch_bar.setRange(0, 1000)
            self._prefetch_bar.setValue(int(1000 * read / size))
            text += f" · {read * 100 // size}%"  # short: the strip is narrow
            detail = tr("progress.folder_bytes", read=format_size(read), size=format_size(size))
        elif done > 0:
            self._prefetch_bar.setRange(0, total)
            self._prefetch_bar.setValue(done)
        else:
            self._prefetch_bar.setRange(0, 0)  # busy: moves on its own
            elapsed = int(time.monotonic() - self._prefetch_since)
            if elapsed >= 3:
                text += f" · {elapsed // 60}:{elapsed % 60:02d}"
        self._prefetch_label.setText(text)
        self._prefetch_label.setToolTip(detail)
        self._prefetch_bar.setToolTip(detail)
        # "Ready" next to a folder that is still loading says the wrong thing,
        # and the strip needs the room.
        self._status_msg.setVisible(False)

    def _on_prefetch_done(self) -> None:
        self._prefetch_label.hide()
        self._prefetch_bar.hide()
        self._status_msg.setVisible(True)
        self._thumbs.set_pass_active(False)
        self._update_thumb_indicator()

    def _on_thumb_progress(self, done: int, total: int) -> None:
        self._thumb_state = (done, total)
        self._update_thumb_indicator()

    def _update_thumb_indicator(self) -> None:
        done, total = self._thumb_state
        show = total > 0 and self._prefetch_bar.isHidden()
        if show:
            self._thumb_bar.setRange(0, total)
            self._thumb_bar.setValue(done)
            self._thumb_label.setText(tr("progress.thumbs_loading", done=done, total=total))
        self._thumb_label.setVisible(show)
        self._thumb_bar.setVisible(show)

    def _unique_files(self, nodes: list[TreeNode]) -> list:
        seen: dict[str, object] = {}
        for node in nodes:
            for entry in iter_file_entries(node):
                seen.setdefault(entry.path, entry)
        return list(seen.values())

    def extract_selected(self) -> None:
        if self._backend is None:
            return
        nodes = self._selected_nodes()
        if not nodes:
            soft_dialog.message(self, tr("extract.title"), tr("extract.select_first"))
            return
        entries = self._unique_files(nodes)
        self._choose_dest_and_extract(entries)

    def extract_all(self) -> None:
        if self._backend is None or not self._nav:
            return
        entries = iter_file_entries(self._nav[0])
        self._choose_dest_and_extract(entries)

    def _choose_dest_and_extract(self, entries: list) -> None:
        """The extraction sheet: what, where to, and whether to show the folder
        when done. Extract starts it in the background."""
        if not entries:
            soft_dialog.message(self, tr("extract.title"), tr("extract.nothing"))
            return
        if self._refuse_while_saving() or self._extracting:
            return
        files = [e for e in entries if not e.is_dir]
        total = sum(max(int(e.size or 0), 0) for e in files)
        name = self._archive_label or tr("crumb.archive_fallback")
        title = (
            tr("extract.sheet_title_one", name=files[0].path.rsplit("/", 1)[-1])
            if len(files) == 1
            else tr("extract.sheet_title", count=len(files))
        )
        summary = tr("extract.sheet_summary", size=format_size(total), archive=name)
        self._close_extract_sheet()
        sheet = ExtractSheet(
            self.centralWidget(),
            title=title,
            summary=summary,
            dest=self._default_extract_dest(),
            reveal=self._settings.extract_reveal,
            top=self._breadcrumb.parentWidget().height(),
            on_choose=self._choose_extract_dest,
            on_extract=lambda dest, reveal: self._start_extract(files, dest, reveal),
            on_cancel=self._close_extract_sheet,
        )
        self._extract_sheet = sheet
        sheet.open_sheet()

    def _default_extract_dest(self) -> str:
        """The folder used last time, else Downloads (or the home folder)."""
        from pathlib import Path

        from PySide6.QtCore import QStandardPaths

        last = self._settings.extract_last_dest
        if last and Path(last).is_dir():
            return last
        downloads = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.DownloadLocation
        )
        return downloads if downloads and Path(downloads).is_dir() else str(Path.home())

    def _choose_extract_dest(self, current: str) -> str | None:
        from PySide6.QtWidgets import QFileDialog

        chosen = QFileDialog.getExistingDirectory(self, tr("extract.choose_dest"), current)
        return chosen or None

    def _close_extract_sheet(self) -> None:
        sheet = self._extract_sheet
        self._extract_sheet = None
        if sheet is not None:
            sheet.hide()
            sheet.deleteLater()

    def _place_extract_sheet(self) -> None:
        if self._extract_sheet is not None:
            self._extract_sheet.place()

    def _start_extract(self, files: list, dest: str, reveal: bool) -> None:
        self._close_extract_sheet()
        if self._backend is None or self._extracting:
            return
        self._settings.set("extract/last_dest", dest)
        self._settings.set("extract/reveal", reveal)
        self._extract_dest = dest
        self._extract_reveal = reveal
        self._extracting = True  # a save waits for this (it replaces the file)
        self._extract_action.setEnabled(False)
        self._extract_all_action.setEnabled(False)
        self._update_extract_button()
        self._ring_timer.stop()
        self._extract_ring.set_value(None)  # busy until the first bytes land
        self._extract_ring.setToolTip(tr("extract.ring_busy"))
        self._extract_ring.show()
        self._set_status(tr("extract.busy"))
        # The details (current file, numbers, speed, time left, Cancel): the
        # extraction window, opened from the ring.
        dialog = ExtractProgressDialog(
            self,
            self._archive_label or tr("crumb.archive_fallback"),
            dest,
            len(files),
            sum(max(int(e.size or 0), 0) for e in files),
        )
        dialog.cancel_requested.connect(self._extract_worker.cancel)
        self._extract_dialog = dialog
        self._extract_worker.start(self._backend, files, dest)

    def _on_extract_ring(self) -> None:
        """While extracting: the details. When done: the files."""
        if self._extracting or self._extract_dialog is None:
            self._show_extract_dialog()
            return
        from pathlib import Path

        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices

        QDesktopServices.openUrl(QUrl.fromLocalFile(str(Path(self._extract_dest))))
        self._extract_ring.hide()

    def _show_extract_dialog(self) -> None:
        dialog = self._extract_dialog
        if dialog is None:
            return
        dialog.show()
        dialog.raise_()
        # Under the ring, at the window's right edge.
        ring = self._extract_ring
        anchor = ring.mapToGlobal(ring.rect().bottomRight())
        dialog.adjustSize()
        dialog.move(anchor.x() - dialog.width() + 8, anchor.y() + 6)

    def _on_extract_progress(self, done: int, total: int, name: str, files: int = 0) -> None:
        if total > 0:
            self._extract_ring.set_value(done / total)
            self._extract_ring.setToolTip(
                tr(
                    "extract.busy_percent",
                    percent=done * 100 // total,
                    name=name.rsplit("/", 1)[-1],
                )
            )
        if self._extract_dialog is not None:
            self._extract_dialog.update_progress(done, total, name, files)

    def _on_extract_finished(self, result: object) -> None:
        self._extracting = False
        self._extract_action.setEnabled(self._backend is not None)
        self._extract_all_action.setEnabled(self._backend is not None)
        self._update_extract_button()

        extracted = getattr(result, "extracted", 0)
        failed = getattr(result, "failed", [])
        cancelled = getattr(result, "cancelled", False)
        # Needs attention (cancelled or failures): the window with the summary.
        # All went well: the ring turns into a check (a click shows the files).
        attention = bool(cancelled or failed)
        if self._extract_dialog is not None:
            self._extract_dialog.show_result(extracted, failed, cancelled, show=attention)
            if attention:
                self._show_extract_dialog()
        if attention:
            self._extract_ring.hide()
        else:
            from archy.ui.main_window.extract_sheet import reveal_label

            self._extract_ring.set_done()
            self._extract_ring.setToolTip(tr("extract.ring_done", action=reveal_label()))
            self._ring_timer.start(10_000)
            if self._extract_reveal and extracted:
                self._on_extract_ring()
        if cancelled:
            self._set_status(tr("extract.status_cancelled", count=extracted))
        elif failed:
            self._set_status(tr("extract.status_failed", count=extracted, failed=len(failed)))
        else:
            self._set_status(tr("extract.status_done", count=extracted, dest=self._extract_dest))
