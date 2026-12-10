"""HTML -> PNG rasterization with a long-lived headless Chromium (Playwright).

The browser is started lazily on first use and reused; pages are rendered one at
a time (a household calendar renders a handful of images per day). With an idle
timeout the browser is shut down after that many seconds without renders, so a
small always-on host (e.g. Home Assistant) only pays Chromium's memory while it
is actually rendering. HTML is written to a file in the render cache so that the
bundled fonts load through file:// URLs without any network access.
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
    def __init__(self, work_dir: Path, idle_timeout: float | None = None):
        self.work_dir = work_dir
        self.idle_timeout = idle_timeout if idle_timeout and idle_timeout > 0 else None
        self._pw = None
        self._browser = None
        self._lock: asyncio.Lock | None = None
        self._start_lock: asyncio.Lock | None = None
        self._active = 0
        self._last_used = 0.0
        self._idle_task: asyncio.Task | None = None

    @property
    def running(self) -> bool:
        return self._browser is not None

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
                args=[
                    "--disable-gpu",
                    "--font-render-hinting=none",
                    "--disable-lcd-text",
                    # Containers often have a tiny /dev/shm; use /tmp instead.
                    "--disable-dev-shm-usage",
                ]
            )
            log.info("Chromium started for display rendering")
        except Exception as exc:
            await self._shutdown()
            raise RasterizerUnavailable(
                "Chromium could not be started. Run `python -m playwright install chromium`."
            ) from exc
        if self.idle_timeout and (self._idle_task is None or self._idle_task.done()):
            self._idle_task = asyncio.create_task(self._idle_watch())

    async def _idle_watch(self):
        """Shut the browser down once no render has run for `idle_timeout` seconds."""
        loop = asyncio.get_running_loop()
        while self._browser is not None:
            delay = self._last_used + self.idle_timeout - loop.time()
            if self._active or delay > 0:
                await asyncio.sleep(max(delay, 1.0))
                continue
            # The start lock keeps new renders waiting in _ensure() until the
            # browser is fully closed; they then start a fresh one.
            async with self._start_lock:
                if self._active == 0 and loop.time() - self._last_used >= self.idle_timeout:
                    await self._shutdown()
                    log.info("Chromium stopped after %.0f s idle", self.idle_timeout)
                    return

    async def render(self, html: str, width: int, height: int) -> bytes:
        # Counted before _ensure() so the idle watcher never closes the browser
        # between start-up and use.
        self._active += 1
        try:
            await self._ensure()
            return await self._render(html, width, height)
        finally:
            self._active -= 1
            self._last_used = asyncio.get_running_loop().time()

    async def _render(self, html: str, width: int, height: int) -> bytes:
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

    async def _shutdown(self):
        if self._browser is not None:
            browser, self._browser = self._browser, None
            try:
                await browser.close()
            except Exception:  # pragma: no cover - already gone
                log.debug("Chromium close failed", exc_info=True)
        if self._pw is not None:
            pw, self._pw = self._pw, None
            await pw.stop()

    async def close(self):
        if self._idle_task is not None:
            self._idle_task.cancel()
            try:
                await self._idle_task
            except asyncio.CancelledError:
                pass
            self._idle_task = None
        await self._shutdown()
        self._lock = None
        self._start_lock = None
