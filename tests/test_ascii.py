import re

import pytest

PIL = pytest.importorskip("PIL")
from PIL import Image, ImageDraw  # noqa: E402

from distrolarp import ascii_art  # noqa: E402

ESC = re.compile(r"\x1b\[[0-9;]*m")


@pytest.fixture
def image(tmp_path):
    """Red disc on a transparent canvas with a wide empty margin."""
    img = Image.new("RGBA", (400, 300), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse((150, 100, 250, 200), fill=(220, 30, 30, 255))
    path = tmp_path / "disc.png"
    img.save(path)
    return path


@pytest.mark.parametrize("style", list(ascii_art.STYLES))
@pytest.mark.parametrize("color", list(ascii_art.COLORS))
def test_styles_and_colours(image, style, color):
    art = ascii_art.convert(image, width=30, style=style, color=color)
    lines = [ESC.sub("", line) for line in art.rstrip("\n").split("\n")]
    assert lines and max(len(line) for line in lines) <= 30
    assert any(line.strip() for line in lines)
    if color == "none" and style != "blocks":
        assert "\x1b" not in art
    if color == "truecolor":
        assert "38;2;" in art


def test_transparent_margin_is_trimmed(image):
    lines = ascii_art.convert(image, width=20, style="ascii", color="none").rstrip("\n").split("\n")
    # the disc fills the whole (trimmed) frame, so the middle row is almost full
    middle = lines[len(lines) // 2]
    assert len(middle.strip()) >= 16


def test_aspect_ratio(image):
    lines = ascii_art.convert(image, width=40, style="ascii", color="none").rstrip("\n").split("\n")
    assert 16 <= len(lines) <= 22  # a circle 40 chars wide is ~20 rows (cells are 1:2)


def test_xterm256_extremes():
    assert ascii_art._xterm256(0, 0, 0) == 16
    assert ascii_art._xterm256(255, 255, 255) == 231
    assert ascii_art._xterm256(255, 0, 0) == 196
