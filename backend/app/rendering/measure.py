"""Text measurement with the bundled fonts (used to decide line wrapping).

Widths come from FreeType via Pillow with the same variable fonts Chromium
renders, with weight and optical size set like CSS does (`font-optical-sizing:
auto` maps opsz to the font size). Pillow's basic layout applies no GPOS
kerning, so widths come out a little *wider* than in the browser: the planner
then wraps slightly early rather than letting text overflow. A test compares
both (tests/test_measure.py).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import ImageFont

FONT_DIR = Path(__file__).parent / "fonts"

FONT_FILES = {
    "inter": "Inter.ttf",
    "fraunces": "Fraunces.ttf",
    "fraunces-italic": "Fraunces-Italic.ttf",
    "grotesk": "SpaceGrotesk.ttf",
}


@dataclass(frozen=True)
class TextStyle:
    font: str  # key of FONT_FILES
    weight: int
    scale: float  # font size relative to the density's body size (CSS --f)
    letter_spacing: float = 0.0  # em
    uppercase: bool = False

    def size(self, f: float) -> float:
        return f * self.scale


@lru_cache(maxsize=256)
def _font(font: str, weight: int, size_q: int) -> ImageFont.FreeTypeFont:
    size = size_q / 4
    ft = ImageFont.truetype(str(FONT_DIR / FONT_FILES[font]), size=max(1, round(size)))
    values = []
    for axis in ft.get_variation_axes():
        name = axis["name"]
        name = name.decode() if isinstance(name, bytes) else name
        if name == "Weight":
            v = weight
        elif name.startswith("Optical"):
            v = size
        else:
            v = axis["default"]
        values.append(min(axis["maximum"], max(axis["minimum"], v)))
    ft.set_variation_by_axes(values)
    return ft


def text_width(text: str, style: TextStyle, f: float) -> float:
    """Rendered width in CSS px of `text` at body size `f`."""
    if not text:
        return 0.0
    size = style.size(f)
    if style.uppercase:
        text = text.upper()
    ft = _font(style.font, style.weight, int(round(size * 4)))
    # The font object is created at a rounded pixel size; correct proportionally.
    width = ft.getlength(text) * size / max(1, round(size))
    return width + style.letter_spacing * size * len(text)
