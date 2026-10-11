"""HTML -> PNG rasterization with a long-lived headless Chromium (Playwright).

The browser is started lazily on first use and reused; pages are rendered one at
a time (a household calendar renders a handful of images per day). HTML is
written to a file in the render cache so that the bundled fonts load through
file:// URLs without any network access.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path

log = logging.getLogger(__name__)


class RasterizerUnavailable(RuntimeError):
    pass


class Rasterizer:
    def __init__(self, work_dir: Path):
        self.work_dir = work_dir
        self._pw = None
        self._browser = None
        self._lock: asyncio.Lock | None = None
        self._start_lock: asyncio.Lock | None = None

    async def _ensure(self):
        if self._lock is None:
            self._lock = asyncio.Lock()
            self._start_lock = asyncio.Lock()
        async with self._start_lock:
            await self._start()

    async def _start(self):
        if self._browser is not None and self._browser.is_connected():
            return
        try:
            from playwright.async_api import async_playwright
        except ImportError as exc:  # pragma: no cover
            raise RasterizerUnavailable("Playwright is not installed") from exc
        try:
            self._pw = await async_playwright().start()
            self._browser = await self._pw.chromium.launch(
                args=["--disable-gpu", "--font-render-hinting=none", "--disable-lcd-text"]
            )
            log.info("Chromium started for display rendering")
        except Exception as exc:
            raise RasterizerUnavailable(
                "Chromium could not be started. Run `python -m playwright install chromium`."
            ) from exc

    async def render(self, html: str, width: int, height: int) -> bytes:
        await self._ensure()
        assert self._lock is not None
        # Unique name per call: concurrent renders of identical HTML must not
        # delete each other's file.
        path = self.work_dir / f"page-{uuid.uuid4().hex}.html"
        path.write_text(html, encoding="utf-8")
        try:
            async with self._lock:
                page = await self._browser.new_page(
                    viewport={"width": width, "height": height}, device_scale_factor=1
                )
                try:
                    await page.goto(path.as_uri(), wait_until="load")
                    await page.evaluate("document.fonts.ready")
                    return await page.screenshot(
                        type="png", clip={"x": 0, "y": 0, "width": width, "height": height}
                    )
                finally:
                    await page.close()
        finally:
            path.unlink(missing_ok=True)

    async def close(self):
        if self._browser is not None:
            await self._browser.close()
            self._browser = None
        if self._pw is not None:
            await self._pw.stop()
            self._pw = None
        self._lock = None
        self._start_lock = None
