from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtGui import QGuiApplication, QImage

from archy.core import ArchiveError
from archy.i18n import tr
from archy.services.frame_grab import grab_name
from archy.ui import soft_dialog


class FrameGrabMixin:
    """Frame grabs from the video preview: the frame on screen as a PNG.

    In an archive that can be edited, the grab is added next to the video as an
    unsaved change (Save keeps it). In one that cannot (RAR, a locked or nested
    archive), the user picks a folder once per session and the grabs go there.
    The video keeps playing where it is: the list updates without rebuilding
    the preview.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    def _bind_frame_grab(self, widget: object, node: object) -> None:
        """Route the grabs of a freshly shown video preview to this window."""
        signal = getattr(widget, "frame_grabbed", None)
        path = getattr(node, "path", None)
        if signal is None or not path or not hasattr(widget, "_zx_grab"):
            return
        signal.connect(lambda image, video=path: self._save_frame_grab(video, image))

    def _save_frame_grab(self, video_path: str, image: QImage | None) -> None:
        if self._backend is None:
            return
        if image is None:
            self._grab_message(tr("grab.no_frame"))
            return
        QGuiApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            data = _png_bytes(image)
        finally:
            QGuiApplication.restoreOverrideCursor()
        if data is None:
            self._grab_message(tr("grab.failed", error=tr("grab.encode_failed")))
            return
        if self._can_edit():
            self._grab_into_archive(video_path, data)
        else:
            self._grab_to_folder(video_path, data)

    # ------------------------------------------------------------ archive
    def _grab_into_archive(self, video_path: str, data: bytes) -> None:
        folder = video_path.rsplit("/", 1)[0] if "/" in video_path else ""
        prefix = f"{folder}/" if folder else ""
        try:
            entries = self._backend.list_effective_entries()
        except ArchiveError as exc:
            self._grab_message(tr("grab.failed", error=str(exc)))
            return
        existing = [
            e.path[len(prefix) :]
            for e in entries
            if e.path.startswith(prefix) and "/" not in e.path[len(prefix) :].rstrip("/")
        ]
        name = grab_name(video_path, existing)
        self._backend.write_bytes(prefix + name, data)
        self._refresh_listing_keep_preview(video_path)
        self._update_dirty_state()
        self._update_edit_actions()
        self._grab_message(tr("grab.added", name=name))

    def _refresh_listing_keep_preview(self, select_path: str) -> None:
        """Show the new entry in the list, while the preview (the video, its
        position, its temp data) stays exactly as it is. A full folder refresh
        would start a new folder context, which drops the folder buffer the
        video may be playing from."""
        try:
            entries = self._backend.list_effective_entries()
        except ArchiveError:
            return
        self._rebuild_nav(entries)
        self._preview_frozen = True
        try:
            if self._searching:
                self._run_archive_search(self._search.text())
            else:
                self._model.set_folder(self._nav[-1])
                self._rebuild_breadcrumb()
            self._thumbs.set_folder(self._display_folder_files())
            self._update_counts()
            self._select_path(select_path)
        finally:
            self._preview_frozen = False

    # ------------------------------------------------------------- folder
    def _grab_to_folder(self, video_path: str, data: bytes) -> None:
        folder = getattr(self, "_grab_dir", None)
        if folder is None or not Path(folder).is_dir():
            from PySide6.QtWidgets import QFileDialog

            chosen = QFileDialog.getExistingDirectory(self, tr("grab.choose_folder"))
            if not chosen:
                return
            folder = Path(chosen)
            self._grab_dir = folder
        try:
            existing = [p.name for p in Path(folder).iterdir()]
        except OSError as exc:
            self._grab_message(tr("grab.failed", error=str(exc)))
            return
        name = grab_name(video_path, existing)
        target = Path(folder) / name
        try:
            with target.open("xb") as handle:  # never replaces a file
                handle.write(data)
        except OSError as exc:
            soft_dialog.message(self, tr("grab.title"), tr("grab.failed", error=str(exc)))
            return
        self._grab_message(tr("grab.saved_to", path=str(target)))

    def _grab_message(self, text: str) -> None:
        self._set_status(text)
        if self._fs_window is not None:
            self._fs_window.show_toast(text, 2600)


def _png_bytes(image: QImage) -> bytes | None:
    """The frame as PNG bytes, encoded in memory. Video has no transparency,
    so it is stored as plain RGB."""
    if image.hasAlphaChannel():
        image = image.convertToFormat(QImage.Format.Format_RGB32)
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    if not image.save(buffer, "PNG"):
        return None
    return bytes(buffer.data().data())
