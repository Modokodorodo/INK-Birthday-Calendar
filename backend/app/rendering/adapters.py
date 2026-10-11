"""Device-specific image adapters.

Each adapter turns the RGB screenshot of a layout into:

1. a *quantized* image restricted to the panel's palette (`quantize`),
2. a *preview* of that image, either with exact palette colours or with a
   "paper" look approximating the real panel (`preview`),
3. the *device payload* in the byte layout the firmware driver expects
   (`encode`).

Grayscale and colour panels deliberately do not share an encoding: TRMNL-style
1-bit panels take packed bits; Waveshare Spectra 6 panels take 4-bit palette
indices with vendor-specific colour codes.
"""

from __future__ import annotations

from dataclasses import dataclass

from PIL import Image

# Colours the HTML layouts use. Layouts only use these exact values so that
# quantization is lossless for colour panels.
PURE = {
    "black": (0, 0, 0),
    "white": (255, 255, 255),
    "red": (255, 0, 0),
    "yellow": (255, 255, 0),
    "blue": (0, 0, 255),
    "green": (0, 255, 0),
}

# Approximate appearance of real panels (for the simulator's paper look).
PAPER_MONO = {"black": (34, 34, 36), "white": (226, 224, 216)}
PAPER_SPECTRA6 = {
    "black": (36, 36, 40),
    "white": (224, 222, 212),
    "red": (172, 44, 40),
    "yellow": (222, 190, 52),
    "blue": (44, 74, 148),
    "green": (58, 108, 70),
}


def _palette_image(colors: list[tuple[int, int, int]]) -> Image.Image:
    pal = Image.new("P", (1, 1))
    flat = [c for rgb in colors for c in rgb]
    flat += [0, 0, 0] * (256 - len(colors))
    pal.putpalette(flat)
    return pal


@dataclass(frozen=True)
class Mono1Adapter:
    """1-bit black/white. Text-only layouts look best with a hard threshold."""

    key: str = "mono1"
    threshold: int = 150
    payload_format: str = "1bpp-msb, bit set = white, rows padded to 8 px"

    names = ("black", "white")

    def quantize(self, img: Image.Image, dither: bool = False) -> Image.Image:
        gray = img.convert("L")
        if dither:
            return gray.convert("1")  # Floyd–Steinberg
        return gray.point(lambda v: 255 if v >= self.threshold else 0, mode="1")

    def preview(self, q: Image.Image, look: str = "exact") -> Image.Image:
        if look != "paper":
            return q.convert("RGB")
        gray = q.convert("L")
        black, white = PAPER_MONO["black"], PAPER_MONO["white"]
        channels = [gray.point(lambda v, c=c: white[c] if v else black[c]) for c in range(3)]
        return Image.merge("RGB", channels)

    def encode(self, q: Image.Image) -> bytes:
        return q.convert("1").tobytes()

    def to_png_image(self, q: Image.Image) -> Image.Image:
        return q.convert("1")


@dataclass(frozen=True)
class Spectra6Adapter:
    """Six-colour E Ink Spectra 6 (e.g. Waveshare 7.3" E)."""

    key: str = "spectra6"
    payload_format: str = "4bpp, 2 px per byte (high nibble first), Waveshare colour codes"

    names = ("black", "white", "yellow", "red", "blue", "green")
    # Colour codes used by Waveshare's EPD_7IN3E driver (verify on hardware).
    codes = (0x0, 0x1, 0x2, 0x3, 0x5, 0x6)

    def quantize(self, img: Image.Image, dither: bool = False) -> Image.Image:
        pal = _palette_image([PURE[n] for n in self.names])
        return img.convert("RGB").quantize(
            palette=pal, dither=Image.Dither.FLOYDSTEINBERG if dither else Image.Dither.NONE
        )

    def preview(self, q: Image.Image, look: str = "exact") -> Image.Image:
        table = PAPER_SPECTRA6 if look == "paper" else PURE
        out = q.copy()
        out.putpalette(_palette_image([table[n] for n in self.names]).getpalette())
        return out.convert("RGB")

    def encode(self, q: Image.Image) -> bytes:
        idx = q.tobytes()  # one palette index per pixel
        codes = self.codes
        out = bytearray((len(idx) + 1) // 2)
        for i in range(0, len(idx) - 1, 2):
            out[i // 2] = (codes[idx[i]] << 4) | codes[idx[i + 1]]
        if len(idx) % 2:
            out[-1] = codes[idx[-1]] << 4
        return bytes(out)

    def to_png_image(self, q: Image.Image) -> Image.Image:
        return q


ADAPTERS = {"mono1": Mono1Adapter(), "spectra6": Spectra6Adapter()}


def adapter_for(color_mode: str):
    return ADAPTERS["spectra6"] if color_mode == "spectra6" else ADAPTERS["mono1"]
