"""Names for frame grabs taken from a video preview.

A grab of ``clip.mp4`` is called ``clip_framegrab_1.png``; the next grab from
the same video gets ``_2``, and so on. The number continues after the highest
one already in the folder, so a grab never replaces an earlier one. Qt-free so
it can be tested headless.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import PurePosixPath

GRAB_SUFFIX = ".png"


def grab_name(video_name: str, existing: Iterable[str]) -> str:
    """The name for the next grab of ``video_name`` among the file names
    ``existing`` in the folder it goes to (names only, no folders)."""
    name = video_name.replace("\\", "/").rsplit("/", 1)[-1]
    stem = PurePosixPath(name).stem or name
    pattern = re.compile(
        re.escape(stem) + r"_framegrab_(\d+)" + re.escape(GRAB_SUFFIX), re.IGNORECASE
    )
    highest = 0
    for other in existing:
        match = pattern.fullmatch(other)
        if match is not None:
            highest = max(highest, int(match.group(1)))
    return f"{stem}_framegrab_{highest + 1}{GRAB_SUFFIX}"
