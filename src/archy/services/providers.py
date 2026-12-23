from __future__ import annotations

import contextlib
import io
from pathlib import Path

from PySide6.QtCore import QEvent, QIODevice, QObject, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QFontDatabase, QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QPlainTextEdit,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from archy.i18n import tr
from archy.services import file_details
from archy.services.image_decode import MemoryDevice, decode_image
from archy.services.preview import PreviewKind, kind_for_name
from archy.services.text_decode import decode_text, looks_binary
from archy.ui import theme
from archy.ui.image_view import ImageView


class _BytesReader(io.RawIOBase):
    """A seekable, read-only file over a memoryview: the video bytes the
    player plays from, read a second time without copying them."""

    def __init__(self, view: memoryview) -> None:
        super().__init__()
        self._view = view
        self._pos = 0

    def readable(self) -> bool:
        return True

    def seekable(self) -> bool:
        return True

    def readinto(self, buffer) -> int:  # noqa: ANN001 - a writable buffer
        chunk = self._view[self._pos : self._pos + len(buffer)]
        size = len(chunk)
        buffer[:size] = chunk
        self._pos += size
        return size

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_CUR:
            offset += self._pos
        elif whence == io.SEEK_END:
            offset += len(self._view)
        self._pos = max(0, offset)
        return self._pos

    def tell(self) -> int:
        return self._pos


class _VideoContainer(QWidget):
    """The video preview's root widget. It is focusable so the keyboard reaches
    it: Space toggles play/pause, and while paused the mouse wheel steps
    frame-by-frame (up = forward, down = back). The builder wires the two
    callbacks below; the mouse wheel works whenever the pointer is over the
    video, focus or not.

    ``grab_requested`` carries the player's position (ms) when the user grabs
    the frame; ``_zx_grab_source`` (when set) opens a fresh, seekable copy of
    the video to decode that frame from. The window decodes and stores it."""

    grab_requested = Signal(int)

    def __init__(self) -> None:
        super().__init__()
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._zx_toggle = None  # () -> None : play/pause
        self._zx_step = None  # (direction: int) -> None : frame step when paused

    def keyPressEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        if event.key() == Qt.Key.Key_Space and self._zx_toggle is not None:
            self._zx_toggle()
            event.accept()
            return
        super().keyPressEvent(event)

    def wheelEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        if self._zx_step is not None and event.angleDelta().y() != 0:
            self._zx_step(1 if event.angleDelta().y() > 0 else -1)
            event.accept()
            return
        super().wheelEvent(event)


_CLICK_SLOP = 4  # px of movement below which a press+release is a click, not a drag


class _VideoStage(QScrollArea):
    """The picture of a video, like a photo: fitted to the pane, or at 100%
    (one video pixel per screen point) with the hand to drag it around. A
    click toggles the two (zooming in on the clicked point), and so does the
    100% button under the video. The wheel is left to the container, which
    steps frames while paused."""

    mode_changed = Signal(bool)  # True at 100%

    def __init__(self, video: QWidget, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("videoStage")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.viewport().setAutoFillBackground(False)
        self._video = video
        self._native = QSize()
        self._actual = False
        self._press: QPoint | None = None  # where the button went down, in the video
        self._press_global = QPoint()  # the same point on screen
        self._scroll_at_press = QPoint()
        self.setWidget(video)
        self.setWidgetResizable(True)
        video.installEventFilter(self)

    # ------------------------------------------------------------- state
    @property
    def actual(self) -> bool:
        return self._actual

    def set_native_size(self, size: QSize) -> None:
        if size.isValid() and size != self._native:
            self._native = QSize(size)
            if self._actual:
                self._video.resize(self._native)
                self._update_cursor()

    def _larger_than_view(self) -> bool:
        view = self.viewport().size()
        return self._native.width() > view.width() or self._native.height() > view.height()

    def toggle(self, at: QPoint | None = None) -> None:
        """Fit <-> 100%; ``at`` (in video coordinates) stays under the pointer."""
        if self._actual:
            self.fit()
        else:
            self.to_actual(at)

    def fit(self) -> None:
        self._actual = False
        self.setWidgetResizable(True)
        self._update_cursor()
        self.mode_changed.emit(False)

    def to_actual(self, at: QPoint | None = None) -> None:
        if not self._native.isValid():
            return  # the size is not known yet (nothing decoded)
        shown = self._video.size()
        if at is not None and shown.width() > 0 and shown.height() > 0:
            fx, fy = at.x() / shown.width(), at.y() / shown.height()
            in_view = self._video.mapTo(self.viewport(), at)
        else:
            fx = fy = 0.5
            in_view = self.viewport().rect().center()
        self._actual = True
        self.setWidgetResizable(False)
        self._video.resize(self._native)
        self.horizontalScrollBar().setValue(round(fx * self._native.width() - in_view.x()))
        self.verticalScrollBar().setValue(round(fy * self._native.height() - in_view.y()))
        self._update_cursor()
        self.mode_changed.emit(True)

    def _update_cursor(self) -> None:
        if self._actual and self._larger_than_view():
            self._video.setCursor(Qt.CursorShape.OpenHandCursor)
        else:
            self._video.setCursor(Qt.CursorShape.ArrowCursor)

    def _scroll_to(self, target: QPoint) -> None:
        """Both scroll bars at once: the video moves in one step, not first
        sideways and then up or down (two moves and two repaints per mouse
        move)."""
        horizontal, vertical = self.horizontalScrollBar(), self.verticalScrollBar()
        x = max(horizontal.minimum(), min(target.x(), horizontal.maximum()))
        y = max(vertical.minimum(), min(target.y(), vertical.maximum()))
        if x == horizontal.value() and y == vertical.value():
            return
        self.setUpdatesEnabled(False)
        try:
            horizontal.setValue(x)
            vertical.setValue(y)
        finally:
            self.setUpdatesEnabled(True)

    # ------------------------------------------------------------- events
    def resizeEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        super().resizeEvent(event)
        self._update_cursor()

    def wheelEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        event.ignore()  # to the container: frame steps while paused

    def eventFilter(self, obj, event) -> bool:  # noqa: ANN001, N802 - Qt override
        if obj is not self._video:
            return super().eventFilter(obj, event)
        kind = event.type()
        if kind == QEvent.Type.MouseButtonPress and event.button() == Qt.MouseButton.LeftButton:
            self._press = event.position().toPoint()
            self._press_global = event.globalPosition().toPoint()
            self._scroll_at_press = QPoint(
                self.horizontalScrollBar().value(), self.verticalScrollBar().value()
            )
            if self._actual and self._larger_than_view():
                self._video.setCursor(Qt.CursorShape.ClosedHandCursor)
            return True
        if kind == QEvent.Type.MouseMove and self._press is not None:
            if self._actual:
                # Measured on screen: the video moves under the pointer while it
                # is dragged, so a position in the video (or one mapped through
                # where the video is now) shifts with every step and the picture
                # jitters back and forth.
                delta = event.globalPosition().toPoint() - self._press_global
                self._scroll_to(self._scroll_at_press - delta)
            return True
        if kind == QEvent.Type.MouseButtonRelease and self._press is not None:
            press, self._press = self._press, None
            scrolled = QPoint(self.horizontalScrollBar().value(), self.verticalScrollBar().value())
            dragged = (scrolled - self._scroll_at_press).manhattanLength()
            moved = (event.globalPosition().toPoint() - self._press_global).manhattanLength()
            if dragged <= _CLICK_SLOP and moved <= _CLICK_SLOP:
                self.toggle(press)
            else:
                self._update_cursor()
            return True
        # QScrollArea follows its widget's size (its scroll ranges) here too.
        return super().eventFilter(obj, event)


class DetailsSource(QObject):
    """What a preview found out about its file (see services/file_details.py),
    for the line under the file name. ``changed`` fires when it is known later,
    such as a video's length once the player has opened it."""

    changed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.items: file_details.Details = []

    def set(self, items: file_details.Details) -> None:
        if items != self.items:
            self.items = list(items)
            self.changed.emit()


def details_of(widget: QWidget, items: file_details.Details | None = None) -> DetailsSource:
    """The widget's DetailsSource (created on first use), optionally filled."""
    source = getattr(widget, "_zx_details", None)
    if source is None:
        source = DetailsSource(widget)
        widget._zx_details = source  # type: ignore[attr-defined]
    if items is not None:
        source.set(items)
    return source


def _format_ms(ms: int) -> str:
    if ms <= 0:
        return "0:00"
    total = ms // 1000
    return f"{total // 60}:{total % 60:02d}"


# Qt preview widgets built entirely from in-memory bytes. Nothing is written to
# disk. This module imports PySide6, so it is never pulled in by the Qt-free
# core tests; the pure decoding logic lives in text_decode.py and is tested on
# its own.

_INFO_STYLE = "padding:6px 10px;"


def _message(text: str) -> QWidget:
    label = QLabel(text)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setWordWrap(True)
    return label


class _ClickSlider(QSlider):
    """The video seek bar: a click jumps there, and the handle can be dragged
    (from wherever it was grabbed). Emits sliderMoved while dragging and
    sliderReleased at the end, like a normal QSlider."""

    def _value_at(self, x: float) -> int:
        span = self.maximum() - self.minimum()
        frac = min(1.0, max(0.0, x / max(1, self.width())))
        return self.minimum() + round(span * frac)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        if event.button() == Qt.MouseButton.LeftButton and self.maximum() > self.minimum():
            self.setSliderDown(True)  # also stops position updates fighting the drag
            value = self._value_at(event.position().x())
            self.setValue(value)
            self.sliderMoved.emit(value)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        if self.isSliderDown():
            value = self._value_at(event.position().x())
            if value != self.value():
                self.setValue(value)
                self.sliderMoved.emit(value)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001, N802 - Qt override
        if self.isSliderDown() and event.button() == Qt.MouseButton.LeftButton:
            self.setValue(self._value_at(event.position().x()))
            self.setSliderDown(False)  # emits sliderReleased
            event.accept()
            return
        super().mouseReleaseEvent(event)


# Emoji and symbol fonts per platform, tried after the monospace font for any
# character it lacks (Qt falls back on its own too, but naming them makes the
# colour emoji fonts win over a random font that happens to have the glyph).
_FALLBACK_FAMILIES = (
    "Apple Color Emoji",  # macOS
    "Segoe UI Emoji",  # Windows
    "Segoe UI Symbol",
    "Noto Color Emoji",  # Linux
    "Noto Sans Symbols 2",
)


def text_font():  # noqa: ANN201 - QFont
    """The font for text previews: the system monospace font, with emoji and
    symbol fonts as fallbacks."""
    from PySide6.QtGui import QFontInfo

    font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
    # The resolved family, not the alias ("Monospace" on Linux): an alias that
    # does not match a real font is skipped, and then an emoji font (they have
    # digits and spaces too, for keycaps) would draw the plain text.
    primary = QFontInfo(font).family() or font.family()
    available = set(QFontDatabase.families())
    fallbacks = [f for f in _FALLBACK_FAMILIES if f in available and f != primary]
    font.setFamilies([primary, *fallbacks])
    return font


def make_text_edit(text: str, *, editable: bool) -> QPlainTextEdit:
    """A notepad-style text field using the app palette (readable in any theme).

    ``editable`` False makes it a read-only preview; True lets the user edit and
    the window save the result back into the archive.
    """
    view = QPlainTextEdit()
    view.setReadOnly(not editable)
    view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
    view.setFont(text_font())
    view.setPlainText(text)
    view.document().setModified(False)
    return view


def make_text_preview(
    name: str,
    text: str,
    *,
    editable: bool,
    resources=None,  # noqa: ANN001
) -> tuple[QWidget, QPlainTextEdit]:
    """The text preview for ``name``: syntax colours by file type, for
    HTML/Markdown a rendered page and for CSV a table, each with a switch to
    the source, and Ctrl+F to find in the file (see services/text_view.py).
    ``resources`` reads stylesheets/images next to the file in the archive.
    Returns (widget to show, the text field)."""
    from archy.services.text_view import make_text_view

    return make_text_view(
        name, text, editable=editable, make_edit=make_text_edit, resources=resources
    )


def _build_text(name: str, data: bytes) -> QWidget:
    if looks_binary(data):
        return _message(tr("preview.binary", name=name))
    decoded = decode_text(data)
    widget, _edit = make_text_preview(name, decoded.text, editable=False)
    details_of(widget, file_details.text_details(decoded.text, decoded.encoding))
    return widget


def _build_image(name: str, data: bytes) -> QWidget:
    image = decode_image(data, name=name)  # upright; HEIC/AVIF, RAW and PSD too
    if image.isNull():
        return _message(tr("preview.image_failed", name=name))

    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(0)

    viewer = ImageView()
    viewer.setObjectName("imageViewer")
    viewer.set_image(image)

    def _cleanup() -> None:
        viewer.release()

    # Expose the viewer + rotate so the preview panel's own chrome can drive it.
    container._zx_cleanup = _cleanup  # type: ignore[attr-defined]
    container._zx_image_view = viewer  # type: ignore[attr-defined]
    from archy.services.raw_decode import is_raw

    details_of(
        container,
        file_details.image_details(data, image.width(), image.height(), raw=is_raw(name)),
    )

    layout.addWidget(viewer, stretch=1)
    return container


def _build_pdf(name: str, source: bytes | Path | QIODevice) -> QWidget:
    try:
        from PySide6.QtPdf import QPdfDocument
        from PySide6.QtPdfWidgets import QPdfView
    except Exception:  # noqa: BLE001 - QtPdf may be absent on some builds
        return _message(tr("preview.no_pdf", name=name))

    container = QWidget()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)

    document = QPdfDocument(container)
    buffer = None
    if isinstance(source, QIODevice):
        # Encrypted temp file: QPdfDocument reads through the decrypting device
        # on demand; nothing raw ever touches the disk.
        buffer = source
        document.load(source)
        container._pdf_device = source  # type: ignore[attr-defined]
    elif isinstance(source, (bytes, bytearray)):
        # Feed the bytes to QPdfDocument through an in-memory buffer, no temp
        # file. The document reads on demand, so the buffer must stay alive as
        # long as the document. A buffer Qt made, not a Python QBuffer (see
        # MemoryDevice): the PDF library holds a global lock while it reads,
        # and a Python device would then wait for the GIL.
        memory = MemoryDevice(bytes(source))
        document.load(memory.device)
        _keep_until_destroyed(document, memory)
    else:
        document.load(str(source))

    view = QPdfView(container)
    view.setDocument(document)
    view.setPageMode(QPdfView.PageMode.MultiPage)
    view.setZoomMode(QPdfView.ZoomMode.FitInView)  # page fits the panel

    # Keep strong references alive for the lifetime of the widget.
    def _cleanup() -> None:
        document.close()
        if buffer is not None:
            buffer.close()

    container._pdf_document = document  # type: ignore[attr-defined]
    container._zx_cleanup = _cleanup  # type: ignore[attr-defined]

    details = details_of(container)

    def _pdf_details() -> None:
        try:
            ready = document.status() == QPdfDocument.Status.Ready
        except RuntimeError:  # the document is being torn down
            return
        if not ready:
            return
        items: file_details.Details = []
        pages = document.pageCount()
        if pages > 0:
            items.append(("details.pages", file_details.count("details.page_count", pages)))
        for key, field in (
            ("details.title", QPdfDocument.MetaDataField.Title),
            ("details.author", QPdfDocument.MetaDataField.Author),
        ):
            value = str(document.metaData(field) or "").strip()
            if value:
                items.append((key, value))
        details.set(items)

    document.statusChanged.connect(_pdf_details)
    _pdf_details()  # a buffer loads at once

    layout.addWidget(view)
    return container


# Players being torn down (see _dispose_player_async): (player, audio, buffer)
# tuples. Holding the Python wrappers here guarantees Python never destroys a
# player itself - a Python-side delete runs the destructor while holding the
# GIL, which is exactly the deadlock below. Entries drop out once Qt has
# destroyed the objects. app.run() force-exits at quit if any is still here.
_PENDING_VIDEO_TEARDOWNS: list = []


def _dispose_player_async(player: object, audio: object, buffer: object) -> None:
    """Tear a QMediaPlayer down without ever holding the Python GIL.

    Root cause of the macOS hangs (Qt6 FFmpeg backend): pause(), stop(),
    setSource(), setVolume() and the destructor wait for the
    QFFmpeg::AudioRenderer thread, and that renderer calls back into
    PySide-wrapped objects, which needs the GIL. PySide keeps the GIL held for
    the whole C++ call when Python makes it, so the caller holds the GIL while
    waiting for a renderer that is waiting for the GIL: a deadlock. It does not
    matter which thread the Python call is made from - calling from a separate
    QThread.run() only moved the freeze (the GUI thread then blocked on the GIL).
    Moving the player to another thread is not an option either: its internal
    position timer stays behind on the GUI thread and fires on the deleted
    player (crash).

    So Python makes no blocking call at all. We only POST work: queued slot
    invocations (pause, stop) and deleteLater(). Qt then runs them from its own
    C++ event loop on the GUI thread, where the GIL is released - exactly like a
    plain C++ Qt app, in which this teardown is routine. The renderer can take
    the GIL, finish, and the wait completes. Posting never blocks, so this
    function returns immediately.
    """
    from PySide6.QtCore import QMetaObject

    objects = [obj for obj in (player, audio, buffer) if obj is not None]
    record = (player, audio, buffer)
    _PENDING_VIDEO_TEARDOWNS.append(record)

    def _forget() -> None:
        # The last object has been destroyed by Qt; the wrappers are now inert.
        with contextlib.suppress(ValueError):
            _PENDING_VIDEO_TEARDOWNS.remove(record)

    # Events are processed in posting order, so the last object in the list is
    # destroyed last (player first, while its buffer is still alive).
    objects[-1].destroyed.connect(_forget)  # type: ignore[attr-defined]

    queued = Qt.ConnectionType.QueuedConnection
    for slot in ("pause", "stop"):
        with contextlib.suppress(Exception):
            QMetaObject.invokeMethod(player, slot, queued)
    for obj in objects:
        with contextlib.suppress(Exception):
            obj.deleteLater()  # type: ignore[attr-defined] - only posts an event


# What a player or a PDF document reads from (a MemoryDevice), held until that
# reader itself is destroyed, not its widget: a player may outlive the widget
# during the teardown below, and a buffer must never go before its reader.
_HELD_FOR_PLAYERS: dict[int, object] = {}


def _keep_until_destroyed(player: object, held: object) -> None:
    key = id(player)
    _HELD_FOR_PLAYERS[key] = held
    player.destroyed.connect(  # type: ignore[attr-defined]
        lambda *_args, k=key: _HELD_FOR_PLAYERS.pop(k, None)
    )


class _AudioStage(QWidget):
    """What a music file shows instead of a picture: its cover art, or a large
    note, with the title and the artist under it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 12)
        layout.setSpacing(10)
        layout.addStretch(1)
        self._cover = QLabel()
        self._cover.setObjectName("audioCover")
        self._cover.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._cover.setPixmap(theme.symbol_pixmap("music", 96, theme.TEXT_SECONDARY))
        self._title = QLabel()
        self._title.setObjectName("audioTitle")
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setWordWrap(True)
        self._artist = QLabel()
        self._artist.setObjectName("audioArtist")
        self._artist.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._artist.setWordWrap(True)
        layout.addWidget(self._cover)
        layout.addWidget(self._title)
        layout.addWidget(self._artist)
        layout.addStretch(1)

    def show_meta(self, meta, name: str) -> None:  # noqa: ANN001 - QMediaMetaData
        from PySide6.QtMultimedia import QMediaMetaData

        key = QMediaMetaData.Key
        title = _meta_text(meta, key.Title) or name.rsplit("/", 1)[-1]
        artist = _meta_text(meta, key.ContributingArtist) or _meta_text(meta, key.AlbumArtist)
        album = _meta_text(meta, key.AlbumTitle)
        self._title.setText(title)
        self._artist.setText(" · ".join(part for part in (artist, album) if part))
        for cover_key in (key.CoverArtImage, key.ThumbnailImage):
            with contextlib.suppress(Exception):
                image = meta.value(cover_key)
                if image is not None and not image.isNull():
                    ratio = self.devicePixelRatioF()
                    size = int(220 * ratio)
                    pixmap = QPixmap.fromImage(image).scaled(
                        size,
                        size,
                        Qt.AspectRatioMode.KeepAspectRatio,
                        Qt.TransformationMode.SmoothTransformation,
                    )
                    pixmap.setDevicePixelRatio(ratio)
                    self._cover.setPixmap(pixmap)
                    break


def _meta_text(meta, key) -> str:  # noqa: ANN001
    with contextlib.suppress(Exception):
        value = meta.value(key)
        if isinstance(value, (list, tuple)):
            value = ", ".join(str(v) for v in value if v)
        return str(value).strip() if value else ""
    return ""


def _audio_details(meta) -> file_details.Details:  # noqa: ANN001 - QMediaMetaData
    from PySide6.QtMultimedia import QMediaFormat, QMediaMetaData

    key = QMediaMetaData.Key
    items: file_details.Details = []
    artist = _meta_text(meta, key.ContributingArtist) or _meta_text(meta, key.AlbumArtist)
    if artist:
        items.append(("details.artist", artist))
    album = _meta_text(meta, key.AlbumTitle)
    if album:
        items.append(("details.album", album))
    with contextlib.suppress(Exception):
        bitrate = int(meta.value(key.AudioBitRate) or 0)
        if bitrate > 0:
            items.append(("details.bitrate", f"{round(bitrate / 1000)} kbit/s"))
    with contextlib.suppress(Exception):
        codec = meta.value(key.AudioCodec)
        if codec is not None and codec != QMediaFormat.AudioCodec.Unspecified:
            items.append(("details.codec", QMediaFormat.audioCodecName(codec)))
    return items


def _build_video(
    name: str, source: bytes | Path | QIODevice, *, audio_only: bool = False
) -> QWidget:
    try:
        from PySide6.QtCore import QByteArray, QMetaObject, QSize, Qt, QTimer, QUrl
        from PySide6.QtMultimedia import QAudioOutput, QMediaMetaData, QMediaPlayer
        from PySide6.QtMultimediaWidgets import QVideoWidget
        from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton
    except Exception:  # noqa: BLE001 - QtMultimedia may be absent
        return _message(tr("preview.no_video", name=name))

    _SKIP_MS = 10_000
    _SEEK_INTERVAL_MS = 80

    container = _VideoContainer()
    layout = QVBoxLayout(container)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(10)

    player = QMediaPlayer(container)
    audio = QAudioOutput(container)
    player.setAudioOutput(audio)
    if audio_only:
        # Music: the cover art (or a note) with title and artist instead of a
        # picture, and the same controls as a video.
        video = _AudioStage(container)
    else:
        video = QVideoWidget()
        player.setVideoOutput(video)
        stage = _VideoStage(video, container)
        container._video_stage = stage  # type: ignore[attr-defined]
        with contextlib.suppress(Exception):  # the decoded size, once known
            video.videoSink().videoSizeChanged.connect(
                lambda: stage.set_native_size(video.videoSink().videoSize())
            )

    buffer = None
    if isinstance(source, QIODevice):
        # Encrypted temp file (temp-file mode, or too large for RAM): the
        # player reads through the decrypting device, piece by piece. It is
        # torn down after the player, like the in-memory buffer below.
        player.setSourceDevice(source)
        buffer = source
        container._video_device = source  # type: ignore[attr-defined]
    elif isinstance(source, (bytes, bytearray)):
        # In-memory playback: hand the player a buffer over the bytes, no temp
        # file. One that Qt made (MemoryDevice), not a Python QBuffer: the
        # player's demuxer and renderer threads read it, and a Python one would
        # make every read wait for the GIL (stalls, and the teardown deadlock
        # described at _dispose_player_async).
        byte_array = QByteArray(bytes(source))
        memory = MemoryDevice(byte_array)  # shares the bytes, no second copy
        player.setSourceDevice(memory.device)
        _keep_until_destroyed(player, memory)
        container._video_bytes = byte_array  # type: ignore[attr-defined]
        container._zx_grab_source = lambda: _BytesReader(memoryview(byte_array))  # type: ignore[attr-defined]
    else:
        player.setSource(QUrl.fromLocalFile(str(source)))
        container._zx_grab_source = lambda: Path(source).open("rb")  # type: ignore[attr-defined, arg-type]  # noqa: SIM115 - closed by the grab

    # Controls styled to match the image stage: a glass pill with line-SVG icon
    # buttons (rewind 10s / play-pause / forward 10s), a teal seek slider and a
    # mono time readout.
    def _vbtn(icon: str) -> QToolButton:
        button = QToolButton(container)
        button.setObjectName("videoBtn")
        button.setIcon(theme.symbol_icon(icon, 18, "#DFE7EC"))
        button.setIconSize(QSize(18, 18))
        button.setFixedSize(30, 30)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        return button

    back_button = _vbtn("back10")
    play_button = _vbtn("play")
    fwd_button = _vbtn("fwd10")
    zoom_button = None
    if not audio_only:
        zoom_button = _vbtn("zoom_in")
        zoom_button.setToolTip(tr("preview.video_actual"))
        zoom_button.clicked.connect(lambda: stage.toggle())

        def on_mode(actual: bool) -> None:
            zoom_button.setIcon(
                theme.symbol_icon("zoom_out" if actual else "zoom_in", 18, "#DFE7EC")
            )
            zoom_button.setToolTip(tr("preview.video_fit" if actual else "preview.video_actual"))

        stage.mode_changed.connect(on_mode)

    grab_button = None
    if not audio_only:
        grab_button = _vbtn("camera")
        grab_button.setToolTip(tr("preview.video_grab"))

        def grab_frame() -> None:
            # Only the position goes out: the frame is decoded again from the
            # file (see thumbnail_loader.decode_video_frame_at). The player's
            # own frame is never read back: on macOS it is a GPU picture, and
            # QVideoFrame.toImage() on it brought the app down.
            container.grab_requested.emit(int(player.position()))

        grab_button.clicked.connect(grab_frame)
        container._zx_grab = grab_frame  # type: ignore[attr-defined]
    position = _ClickSlider(Qt.Orientation.Horizontal, container)
    position.setObjectName("videoSeek")
    time_label = QLabel("0:00 / 0:00", container)
    time_label.setObjectName("videoTime")

    def _sync_time() -> None:
        time_label.setText(f"{_format_ms(player.position())} / {_format_ms(player.duration())}")

    def toggle() -> None:
        # Posted, not called: pause() waits for the audio renderer, which must
        # never happen while Python holds the GIL (see _dispose_player_async).
        playing = player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        QMetaObject.invokeMethod(
            player, "pause" if playing else "play", Qt.ConnectionType.QueuedConnection
        )

    def skip(delta: int) -> None:
        target = player.position() + delta
        target = max(0, min(target, player.duration()))
        player.setPosition(target)

    def step_frame(direction: int) -> None:
        # Only step while paused; while playing the wheel is ignored. One frame
        # is derived from the video frame rate (fallback 25 fps).
        if player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            return
        fps = 25.0
        with contextlib.suppress(Exception):
            rate = player.metaData().value(QMediaMetaData.Key.VideoFrameRate)
            if rate:
                fps = float(rate)
        step = max(1, round(1000.0 / fps))
        target = max(0, min(player.position() + direction * step, player.duration()))
        player.setPosition(target)

    details = details_of(container)

    def _video_details() -> None:
        items: file_details.Details = []
        if player.duration() > 0:
            items.append(("details.duration", file_details.duration(player.duration())))
        meta = player.metaData()
        if audio_only:
            video.show_meta(meta, name)
            items += _audio_details(meta)
            details.set(items)
            return
        with contextlib.suppress(Exception):
            size = meta.value(QMediaMetaData.Key.Resolution)
            if size is not None and size.width() > 0:
                items.append(
                    ("details.resolution", file_details.dimensions(size.width(), size.height()))
                )
                stage.set_native_size(size)
        with contextlib.suppress(Exception):
            rate = float(meta.value(QMediaMetaData.Key.VideoFrameRate) or 0)
            if rate > 0:
                items.append(("details.frame_rate", f"{rate:.3g} fps"))
        with contextlib.suppress(Exception):
            from PySide6.QtMultimedia import QMediaFormat

            codec = meta.value(QMediaMetaData.Key.VideoCodec)
            if codec is not None and codec != QMediaFormat.VideoCodec.Unspecified:
                items.append(("details.codec", QMediaFormat.videoCodecName(codec)))
        details.set(items)

    def on_duration(duration: int) -> None:
        position.setRange(0, duration)
        _sync_time()
        _video_details()

    def on_position(pos: int) -> None:
        if not position.isSliderDown():
            position.setValue(pos)
            _sync_time()

    # Dragging: the time follows the handle at once; the player seeks to it at
    # most every _SEEK_INTERVAL_MS (each seek decodes from a keyframe, so one
    # per mouse move only queues work), and exactly where the handle is let go.
    seek_timer = QTimer(container)
    seek_timer.setSingleShot(True)
    seek_timer.setInterval(_SEEK_INTERVAL_MS)
    seek_timer.timeout.connect(lambda: player.setPosition(position.value()))

    def on_moved(value: int) -> None:
        time_label.setText(f"{_format_ms(value)} / {_format_ms(player.duration())}")
        if not seek_timer.isActive():
            seek_timer.start()

    def on_released() -> None:
        seek_timer.stop()
        player.setPosition(position.value())

    def on_state(state: object) -> None:
        playing = state == QMediaPlayer.PlaybackState.PlayingState
        play_button.setIcon(theme.symbol_icon("pause" if playing else "play", 18, "#DFE7EC"))

    play_button.clicked.connect(toggle)
    back_button.clicked.connect(lambda: skip(-_SKIP_MS))
    fwd_button.clicked.connect(lambda: skip(_SKIP_MS))
    position.sliderMoved.connect(on_moved)
    position.sliderReleased.connect(on_released)
    player.durationChanged.connect(on_duration)
    player.positionChanged.connect(on_position)
    player.playbackStateChanged.connect(on_state)
    player.metaDataChanged.connect(_video_details)

    control_bar = QFrame(container)
    control_bar.setObjectName("videoControls")
    controls = QHBoxLayout(control_bar)
    controls.setContentsMargins(10, 6, 12, 6)
    controls.setSpacing(6)
    controls.addWidget(back_button)
    controls.addWidget(play_button)
    controls.addWidget(fwd_button)
    controls.addWidget(position, stretch=1)
    controls.addWidget(time_label)
    if grab_button is not None:
        controls.addWidget(grab_button)
    if zoom_button is not None:
        controls.addWidget(zoom_button)

    def cleanup() -> None:
        # THE hard constraint (from repeated macOS stack dumps): on the Qt6
        # FFmpeg backend, any call that waits for the audio-renderer thread -
        # pause(), stop(), setAudioOutput(None), setSource(), setVolume(), the
        # destructor - deadlocks when Python makes it, because Python holds the
        # GIL the renderer needs. So Python must NEVER make those calls here.
        # We only detach the video sink
        # (that call is safe and frees the about-to-be-deleted QVideoWidget), then
        # post the teardown (queued pause/stop + deleteLater) so Qt runs it from
        # its C++ event loop with the GIL released - no Python call ever waits
        # on the renderer, so nothing can deadlock. See _dispose_player_async.
        seek_timer.stop()
        with contextlib.suppress(Exception):
            player.positionChanged.disconnect()
            player.durationChanged.disconnect()
            player.playbackStateChanged.disconnect()
            player.metaDataChanged.disconnect()
        if not audio_only:
            with contextlib.suppress(Exception):
                player.setVideoOutput(None)  # safe; frees the doomed QVideoWidget
        _dispose_player_async(player, audio, buffer)

    container._video_player = player  # type: ignore[attr-defined]
    container._video_audio = audio  # type: ignore[attr-defined]
    container._zx_toggle = toggle  # type: ignore[attr-defined]
    # The wheel steps frames in a paused video; music has no frames.
    container._zx_step = None if audio_only else step_frame  # type: ignore[attr-defined]
    container._zx_cleanup = cleanup  # type: ignore[attr-defined]

    layout.addWidget(video if audio_only else stage, stretch=1)
    layout.addWidget(control_bar)
    return container


def _build_office(name: str, data: bytes) -> QWidget:
    """Word and PowerPoint as a page (the web view when there is one), Excel
    as a table per sheet (services/office.py)."""
    from archy.services import office

    kind = office.kind_of(name)
    try:
        if kind == "excel":
            return _office_sheets(office.excel_sheets(data))
        page = office.word_page(data) if kind == "word" else office.powerpoint_page(data)
    except office.OfficeError as exc:
        if str(exc) == "encrypted":
            return _message(tr("preview.office_encrypted", name=name))
        return _message(tr("preview.office_failed", name=name))
    except Exception:  # noqa: BLE001 - a library choking on an odd file
        return _message(tr("preview.office_failed", name=name))
    return _office_page(name, page)


def _office_page(name: str, page) -> QWidget:  # noqa: ANN001 - office.Page
    from archy.services import web_view

    reader = page.reader()
    if web_view.available():
        view = web_view.make_web_view(name, reader)
        view.set_html(page.html)
        return view
    from archy.services.text_view import OfflineBrowser

    browser = OfflineBrowser(reader)
    browser.setObjectName("htmlPage")
    browser.setHtml(page.html)
    return browser


def _office_sheets(sheets: list) -> QWidget:  # noqa: ANN001 - list[office.Sheet]
    from PySide6.QtWidgets import QTabWidget

    from archy.services.office import MAX_COLUMNS, MAX_ROWS, column_name
    from archy.services.text_view import SheetModel, make_table

    tabs = QTabWidget()
    tabs.setObjectName("sheetTabs")
    tabs.setDocumentMode(True)
    tabs.setTabPosition(QTabWidget.TabPosition.South)  # like a spreadsheet
    tabs.tabBar().setDrawBase(False)
    tabs.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)  # the theme's surface
    for sheet in sheets:
        table = make_table(monospace=False)
        model = SheetModel(sheet.rows, max(1, sheet.columns), column_name)
        model.setParent(table)
        table.setModel(model)
        table.horizontalHeader().setStretchLastSection(False)
        table.resizeColumnsToContents()
        for column in range(model.columnCount()):
            table.setColumnWidth(column, min(table.columnWidth(column), 320))
        holder = QWidget()
        layout = QVBoxLayout(holder)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(table, stretch=1)
        if sheet.more_rows or sheet.more_columns:
            note = QLabel(tr("preview.sheet_cut", rows=MAX_ROWS, columns=MAX_COLUMNS))
            note.setObjectName("sheetNote")
            note.setWordWrap(True)
            layout.addWidget(note)
        tabs.addTab(holder, sheet.title)
    if not sheets:
        return _message(tr("preview.sheet_empty"))
    return tabs


def build_preview_widget(name: str, data: bytes) -> QWidget:
    """Return a Qt widget previewing ``data`` (an entry's in-memory bytes).

    Chooses the provider from the file name. Text and images are implemented;
    PDF and video get a placeholder until their providers land.
    """
    kind = kind_for_name(name)
    if kind is PreviewKind.TEXT:
        return _build_text(name, data)
    if kind is PreviewKind.IMAGE:
        return _build_image(name, data)
    if kind is PreviewKind.PDF:
        return _build_pdf(name, data)
    if kind is PreviewKind.VIDEO:
        return _build_video(name, data)
    if kind is PreviewKind.AUDIO:
        return _build_video(name, data, audio_only=True)
    if kind is PreviewKind.OFFICE:
        return _build_office(name, data)
    return _message(tr("preview.unsupported", name=name))


def build_preview_widget_from_device(name: str, device: QIODevice) -> QWidget:
    """Preview a video or PDF from the encrypted temp store, through a
    decrypting QIODevice (see services/encrypted_device.py): the file is read on
    demand, never loaded whole and never on disk unencrypted."""
    kind = kind_for_name(name)
    if kind is PreviewKind.PDF:
        return _build_pdf(name, device)
    if kind is PreviewKind.VIDEO:
        return _build_video(name, device)
    if kind is PreviewKind.AUDIO:
        return _build_video(name, device, audio_only=True)
    return _message(tr("preview.unsupported", name=name))


def build_preview_widget_from_path(name: str, path: str | Path) -> QWidget:
    """Preview a file that was spilled to a temp file because it was too large
    for RAM (the memory-pressure fallback). Only PDF and video benefit: Qt reads
    both from a path on demand, so the whole file is never loaded into memory.
    """
    kind = kind_for_name(name)
    source = Path(path)
    if kind is PreviewKind.PDF:
        return _build_pdf(name, source)
    if kind is PreviewKind.VIDEO:
        return _build_video(name, source)
    if kind is PreviewKind.AUDIO:
        return _build_video(name, source, audio_only=True)
    return _message(tr("preview.unsupported", name=name))
