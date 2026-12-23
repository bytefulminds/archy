from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import (
    QAbstractTextDocumentLayout,
    QColor,
    QFont,
    QImage,
    QPainter,
    QPalette,
    QTextDocument,
)

from archy.services.text_decode import decode_text, looks_binary

# Thumbnails of documents, so a folder in a thumbnail view shows at a glance
# which files Archy can preview: the first page of a PDF, a rendered HTML or
# Markdown page, the first lines of a text or code file. Made on the
# thumbnail loader's worker threads (QImage and QPainter, no widgets), from the
# bytes in memory like every other thumbnail.
#
# The picture is landscape (WIDTH x HEIGHT), the shape of the tiles' picture
# area, and shows the top of the document: the tiles crop the middle of a
# thumbnail, which for a page would be its least telling part.

WIDTH, HEIGHT = 240, 160
TEXT_BYTES = 16 * 1024  # enough for the first lines (and an HTML page's start)
MAX_PDF_BYTES = 64 * 1024 * 1024  # a PDF is read whole: larger ones stay an icon

_RENDERED = {".html": "html", ".htm": "html", ".xhtml": "html", ".md": "markdown"}
_RENDERED[".markdown"] = "markdown"

_PAPER = QColor("#F6F7F9")
_INK = QColor("#2B3138")
# The first lines of a text file are drawn like the text preview, on a dark
# or a light editor (the app's appearance, see set_dark).
_EDITORS = {
    True: (QColor("#1E1E1E"), QColor("#C8CDD2"), QColor("#6E7681")),
    False: (QColor("#F4F6F8"), QColor("#3A424A"), QColor("#8D969E")),
}
_editor = _EDITORS[True]


# The fonts of the thumbnails. They are drawn on worker threads, so the fonts
# are named families, made once on the main thread (prepare_fonts): never the
# default QFont() or QFontDatabase.systemFont() there. On macOS those resolve
# the system UI font through AppKit, which may only run on the main thread
# (the app crashed with a "trace trap" making a document thumbnail).
_PAGE_FAMILIES = ["Helvetica Neue", "Helvetica", "Segoe UI", "Arial", "Noto Sans", "DejaVu Sans"]
_MONO_FAMILIES = ["JetBrains Mono", "Menlo", "Consolas", "DejaVu Sans Mono", "Courier New"]
_fonts: dict[str, QFont] = {}


def _named_font(families: list[str], pixel_size: int) -> QFont:
    font = QFont(families[0])
    font.setFamilies(families)
    font.setPixelSize(pixel_size)
    return font


def prepare_fonts() -> None:
    """Make the thumbnail fonts; call on the main thread before any
    thumbnail is made (the thumbnail loader does)."""
    if not _fonts:
        _fonts["page"] = _named_font(_PAGE_FAMILIES, 13)
        _fonts["mono"] = _named_font(_MONO_FAMILIES, 9)
        _fonts["cell"] = _named_font(_PAGE_FAMILIES, 9)


def _font(kind: str) -> QFont:
    """A copy of a prepared font (made here from the named families if
    prepare_fonts was not called, still without the system font)."""
    font = _fonts.get(kind)
    if font is None:
        families = _MONO_FAMILIES if kind == "mono" else _PAGE_FAMILIES
        return _named_font(families, 9 if kind != "page" else 13)
    return QFont(font)


def set_dark(dark: bool) -> None:
    """Draw the text thumbnails made from now on for a dark (or light) app."""
    global _editor
    _editor = _EDITORS[bool(dark)]


def _extension(name: str) -> str:
    dot = name.rfind(".")
    return name[dot:].lower() if dot != -1 else ""


def is_rendered(name: str) -> bool:
    """HTML or Markdown: shown as a rendered page, not as lines of text."""
    return _extension(name) in _RENDERED


def is_pdf(name: str) -> bool:
    return _extension(name) == ".pdf"


def text_thumbnail(data: bytes, name: str) -> QImage:
    """A rendered page for HTML/Markdown, else the first lines of the text on
    the editor background (dark or light). A null image for binary data."""
    head = data[:TEXT_BYTES]
    if not head or looks_binary(head):
        return QImage()
    text = decode_text(head, limit=TEXT_BYTES).text
    kind = _RENDERED.get(_extension(name))
    if kind is not None:
        return _rendered_page(text, kind)
    return _text_lines(text)


class _OfflineDocument(QTextDocument):
    """Never loads anything a page refers to (images, stylesheets): a
    thumbnail shows the page's own text and layout only."""

    def loadResource(self, _type, _name):  # noqa: ANN001, ANN201, N802 - Qt override
        return None


def _rendered_page(text: str, kind: str) -> QImage:
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
    image.fill(_PAPER)
    document = _OfflineDocument()
    document.setDocumentMargin(14)
    document.setDefaultFont(_font("page"))
    document.setDefaultStyleSheet(f"body {{ color: {_INK.name()}; }}")
    if kind == "html":
        document.setHtml(text)
    else:
        document.setMarkdown(text)
    # Laid out at twice the width and drawn at half size: a zoomed-out page.
    document.setTextWidth(WIDTH * 2)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.scale(0.5, 0.5)
    # Dark ink whatever the application palette (Archy's is dark: its light
    # text colour would vanish on the page).
    context = QAbstractTextDocumentLayout.PaintContext()
    context.palette.setColor(QPalette.ColorRole.Text, _INK)
    context.clip = QRectF(0, 0, WIDTH * 2, HEIGHT * 2)
    painter.setClipRect(context.clip)
    document.documentLayout().draw(painter, context)
    painter.end()
    return image


def _text_lines(text: str) -> QImage:
    background, ink, dim_ink = _editor
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
    image.fill(background)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    painter.setFont(_font("mono"))  # JetBrains Mono is bundled
    line_height = 12
    top, left = 8, 10
    rows = (HEIGHT - top) // line_height
    lines = text.expandtabs(4).splitlines()[:rows]
    for i, line in enumerate(lines):
        stripped = line.lstrip()
        dim = stripped.startswith(("#", "//", "--", ";", "<!--", "/*", "*"))
        painter.setPen(dim_ink if dim else ink)
        painter.drawText(left, top + (i + 1) * line_height - 3, line[:60])
    painter.end()
    return image


def office_thumbnail(data: bytes, name: str) -> QImage:
    """The preview picture Office saved in the file when there is one (a
    PowerPoint's first slide, usually), else a small page of its text: a
    Word document as a page, a sheet's first rows, a deck's slide text."""
    from archy.services import office

    picture = office.embedded_thumbnail(data)
    if picture is not None:
        from archy.services.image_decode import decode_image

        image = decode_image(picture, QSize(WIDTH * 2, WIDTH * 2))
        if not image.isNull() and not _blank(image):
            return _on_white(image.scaledToWidth(WIDTH, Qt.TransformationMode.SmoothTransformation))
    try:
        kind = office.kind_of(name)
        if kind == "word":
            return _rendered_page(office.word_page(data).body, "html")
        if kind == "powerpoint":
            return _slide_text(office.powerpoint_page(data).body)
        if kind == "excel":
            sheets = office.excel_sheets(data)
            return _sheet_grid(sheets[0].rows[:14] if sheets else [])
    except office.OfficeError:
        return QImage()
    return QImage()


def _blank(image: QImage) -> bool:
    """A preview picture of one colour (an empty first slide or page)."""
    small = image.scaled(16, 16)
    first = small.pixel(0, 0)
    return all(small.pixel(x, y) == first for x in range(16) for y in range(16))


def _slide_text(body: str) -> QImage:
    """The first slide's text on a white 16:9 card."""
    return _rendered_page(body or "", "html")


def _sheet_grid(rows: list[list[str]]) -> QImage:
    """The top left of a sheet: cells on a light grid, the first row bold."""
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
    image.fill(QColor("#FFFFFF"))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    font = _font("cell")
    cell_w, cell_h = 52, 13
    painter.setPen(QColor("#D5D9DE"))
    for x in range(0, WIDTH, cell_w):
        painter.drawLine(x, 0, x, HEIGHT)
    for y in range(0, HEIGHT, cell_h):
        painter.drawLine(0, y, WIDTH, y)
    painter.setPen(_INK)
    for r, row in enumerate(rows[: HEIGHT // cell_h]):
        font.setBold(r == 0)
        painter.setFont(font)
        for c, cell in enumerate(row[: WIDTH // cell_w + 1]):
            rect = QRectF(c * cell_w + 3, r * cell_h, cell_w - 5, cell_h)
            painter.drawText(rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, cell)
    painter.end()
    return image


def _on_white(picture: QImage) -> QImage:
    """The top of ``picture`` on a white thumbnail."""
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
    top = max(0, (HEIGHT - picture.height()) // 2)
    painter.drawImage(0, top, picture)
    painter.end()
    return image


def pdf_thumbnail(data: bytes) -> QImage:
    """The top of a PDF's first page; a null image when it cannot be read
    (damaged, or locked with a password)."""
    from PySide6.QtPdf import QPdfDocument

    from archy.services.image_decode import MemoryDevice

    memory = MemoryDevice(data)  # not a Python QBuffer: see MemoryDevice
    document = QPdfDocument()
    document.load(memory.device)
    try:
        if document.status() != QPdfDocument.Status.Ready or document.pageCount() < 1:
            return QImage()
        page = document.pagePointSize(0)
        if page.width() <= 0 or page.height() <= 0:
            return QImage()
        height = max(HEIGHT, round(WIDTH * page.height() / page.width()))
        rendered = document.render(0, QSize(WIDTH, height))
    finally:
        document.close()
        memory.device.close()
    if rendered.isNull():
        return QImage()
    # PDF pages are usually transparent where nothing is drawn: put them on white.
    image = QImage(WIDTH, HEIGHT, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    painter = QPainter(image)
    painter.drawImage(0, 0, rendered)  # the top of the page
    painter.end()
    return image
