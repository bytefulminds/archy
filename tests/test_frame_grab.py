from __future__ import annotations

from archy.services.frame_grab import grab_name


def test_the_first_grab_is_number_one() -> None:
    assert grab_name("clip.mp4", ["clip.mp4", "other.png"]) == "clip_framegrab_1.png"


def test_the_number_continues_after_the_highest() -> None:
    existing = ["clip_framegrab_1.png", "Clip_Framegrab_7.PNG", "clip_framegrab_x.png"]
    assert grab_name("clip.mp4", existing) == "clip_framegrab_8.png"


def test_only_grabs_of_the_same_video_count() -> None:
    existing = ["clip2_framegrab_5.png", "my clip_framegrab_3.png", "clip_framegrab_2.jpg"]
    assert grab_name("films/clip.mp4", existing) == "clip_framegrab_1.png"


def test_a_name_with_dots_and_regex_characters() -> None:
    existing = ["a.b (1)_framegrab_2.png"]
    assert grab_name("a.b (1).mov", existing) == "a.b (1)_framegrab_3.png"
