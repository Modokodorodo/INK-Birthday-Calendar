"""Rendering pipeline: compose HTML -> rasterize -> adapt to the panel.

Results are cached in memory by a hash of everything that influences the
output, so repeated preview requests and device polls are cheap.
"""

from __future__ import annotations

import hashlib
import io
from collections import OrderedDict
from dataclasses import dataclass

from PIL import Image

from ..calendar import EventRecord, PersonRecord
from .adapters import adapter_for
from .compose import FONT_DIR, DisplayDocument, RenderOptions, compose
from .rasterizer import Rasterizer


@dataclass
class RenderResult:
    document: DisplayDocument
    quantized: Image.Image  # palette-restricted image (upright orientation)
    adapter_key: str
    cache_key: str

    def preview_png(self, look: str = "exact") -> bytes:
        img = adapter_for(self.document.color_mode).preview(self.quantized, look)
        return _png(img)

    def device_image(self, flip: bool = False) -> Image.Image:
        """Quantized image in the panel's native (landscape) orientation.

        Portrait layouts are rotated a quarter turn; `flip` adds 180° for a
        panel mounted the other way round.
        """
        angle = (-90 if self.document.is_portrait else 0) + (180 if flip else 0)
        return self.quantized.rotate(angle, expand=True) if angle else self.quantized

    def device_png(self, flip: bool = False) -> bytes:
        adapter = adapter_for(self.document.color_mode)
        return _png(adapter.to_png_image(self.device_image(flip)))

    def device_raw(self, flip: bool = False) -> bytes:
        return adapter_for(self.document.color_mode).encode(self.device_image(flip))

    def device_version(self, flip: bool = False) -> str:
        """Content hash of the device payload (stable across identical renders)."""
        return hashlib.sha256(self.device_raw(flip)).hexdigest()[:16]

    @property
    def version(self) -> str:
        return self.device_version(False)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


class RenderPipeline:
    def __init__(self, rasterizer: Rasterizer, cache_size: int = 48):
        self.rasterizer = rasterizer
        self._cache: OrderedDict[str, RenderResult] = OrderedDict()
        self._cache_size = cache_size

    @staticmethod
    def font_base_file() -> str:
        return FONT_DIR.as_uri()

    def compose(self, persons: list[PersonRecord], events: list[EventRecord], opts: RenderOptions) -> DisplayDocument:
        return compose(persons, events, opts, self.font_base_file())

    async def render(
        self,
        persons: list[PersonRecord],
        events: list[EventRecord],
        opts: RenderOptions,
        dither: bool = False,
    ) -> RenderResult:
        doc = self.compose(persons, events, opts)
        key = hashlib.sha256(
            f"{doc.html}|{doc.width}x{doc.height}|{doc.color_mode}|{dither}".encode()
        ).hexdigest()
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        png = await self.rasterizer.render(doc.html, doc.width, doc.height)
        rgb = Image.open(io.BytesIO(png)).convert("RGB")
        adapter = adapter_for(doc.color_mode)
        result = RenderResult(
            document=doc,
            quantized=adapter.quantize(rgb, dither=dither),
            adapter_key=adapter.key,
            cache_key=key,
        )
        self._cache[key] = result
        while len(self._cache) > self._cache_size:
            self._cache.popitem(last=False)
        return result
