from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QObject, Signal
from PySide6.QtGui import QImage

from archy.core import ArchiveError
from archy.i18n import tr
from archy.services.frame_grab import grab_name
from archy.ui import soft_dialog
from archy.ui.thumbnail_loader import decode_video_frame_at


class _GrabRelay(QObject):
    """Brings a grab decoded on a worker thread back to the window's thread:
    (video path, PNG bytes or None)."""

    done = Signal(str, object)


class FrameGrabMixin:
    """Frame grabs from the video preview: the frame on screen as a PNG.

    The preview only sends the player's position; the frame is decoded again
    from the video on a worker thread (PyAV, in software, at the video's own
    resolution and upright), so the player is never touched and the window
    does not stall on a 4K frame.

    In an archive that can be edited, the grab is added next to the video as an
    unsaved change (Save keeps it). In one that cannot (RAR, a locked or nested
    archive), the user picks a folder once per session and the grabs go there.
    The video keeps playing where it is: the list updates without rebuilding
    the preview.

    Mixin for :class:`MainWindow`; relies on attributes/methods defined there.
    """

    def _bind_frame_grab(
        self, widget: object, node: object, opener: Callable[[], object] | None = None
    ) -> None:
        """Route the grabs of a freshly shown video preview to this window.
        ``opener`` opens a fresh, seekable copy of the video; without one the
        preview's own (``_zx_grab_source``) is used."""
        signal = getattr(widget, "grab_requested", None)
        path = getattr(node, "path", None)
        opener = opener or getattr(widget, "_zx_grab_source", None)
        if signal is None or not path or opener is None:
            return
        signal.connect(
            lambda ms, video=path, open_=opener: self._start_frame_grab(video, open_, ms)
        )

    def _start_frame_grab(self, video_path: str, opener: Callable[[], object], ms: int) -> None:
        if self._backend is None:
            return
        relay = getattr(self, "_grab_relay", None)
        if relay is None:
            relay = self._grab_relay = _GrabRelay(self)  # type: ignore[arg-type]
            relay.done.connect(self._finish_frame_grab)
        self._set_status(tr("grab.working"))

        def work() -> None:
            data = None
            try:
                source = opener()
                try:
                    image = decode_video_frame_at(source, ms)
                finally:
                    close = getattr(source, "close", None)
                    if callable(close):
                        close()
                if image is not None and not image.isNull():
                    data = _png_bytes(image)
            except Exception:  # noqa: BLE001 - reported as a failed grab
                data = None
            relay.done.emit(video_path, data)

        threading.Thread(target=work, name="archy-frame-grab", daemon=True).start()

    def _finish_frame_grab(self, video_path: str, data: object) -> None:
        if self._backend is None:
            return
        if not isinstance(data, bytes):
            self._grab_message(tr("grab.failed", error=tr("grab.no_frame")))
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
