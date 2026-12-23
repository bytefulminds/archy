"""Decoding images on several threads at once must never hang.

A QBuffer made in Python asks for the GIL on every call Qt makes on it. While
an image reader picks its format plugin, Qt holds a global lock and asks the
device questions; a thread that holds the GIL and waits for that lock then
deadlocks with it (seen on macOS: the app froze while browsing a 7z). The
decoder now reads from a buffer Qt made itself. The check runs in a child
process, so a hang fails the test instead of stopping the suite.
"""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from pathlib import Path

_CHILD = textwrap.dedent(
    """
    import threading, time
    from PySide6.QtCore import QBuffer, QIODevice, QSize
    from PySide6.QtGui import QColor, QGuiApplication, QImage
    app = QGuiApplication([])
    from archy.services import image_decode

    image = QImage(64, 48, QImage.Format.Format_RGB32)
    image.fill(QColor(9, 80, 200))
    out = QBuffer()
    out.open(QIODevice.OpenModeFlag.WriteOnly)
    image.save(out, "JPEG")
    data = bytes(out.data().data())

    stop = time.monotonic() + 4
    def thumbnails():  # like the thumbnail pool: size() first, keeping the GIL
        while time.monotonic() < stop:
            assert not image_decode.decode_image(data, QSize(32, 32)).isNull()
    workers = [threading.Thread(target=thumbnails, daemon=True) for _ in range(6)]
    for worker in workers:
        worker.start()
    while time.monotonic() < stop:  # like the preview: a full read
        assert not image_decode.decode_image(data).isNull()
    for worker in workers:
        worker.join()
    print("done")
    """
)


def test_decoding_on_many_threads_does_not_hang() -> None:
    src = Path(__file__).resolve().parents[1] / "src"
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(src), env.get("PYTHONPATH")]))
    try:
        result = subprocess.run(  # noqa: S603 - our own interpreter and code
            [sys.executable, "-c", _CHILD],
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
        )
    except subprocess.TimeoutExpired as error:
        raise AssertionError("image decoding on several threads hung") from error
    assert result.returncode == 0, result.stderr
    assert "done" in result.stdout
