"""Display composition, image adapters and (when Chromium is available) PNGs."""

import asyncio
import datetime as dt
import io

import pytest
from PIL import Image

from app.rendering.adapters import Mono1Adapter, Spectra6Adapter
from app.rendering.compose import RenderOptions, compose
from app.rendering.pipeline import RenderPipeline
from app.rendering.rasterizer import Rasterizer, RasterizerUnavailable
from app.sample_data import EVENTS, PERSONS
from app.calendar import EventRecord, PersonRecord

PERSON_RECORDS = [PersonRecord(i, n, m, d, y, True, c) for i, (n, m, d, y, c) in enumerate(PERSONS, 1)]
EVENT_RECORDS = [EventRecord(id=i, **{"all_day": True, **e}) for i, e in enumerate(EVENTS, 1)]

DATES = [dt.date(2026, 10, 11), dt.date(2026, 12, 25), dt.date(2027, 1, 1), dt.date(2028, 2, 29), dt.date(2027, 3, 21)]


@pytest.mark.parametrize("variant", ["minimal", "timeline", "typographic"])
@pytest.mark.parametrize("orientation", ["landscape", "portrait"])
@pytest.mark.parametrize("date", DATES)
def test_compose_all_variants(variant, orientation, date):
    doc = compose(PERSON_RECORDS, EVENT_RECORDS, RenderOptions(date=date, variant=variant, orientation=orientation), "/fonts/")
    assert (doc.width, doc.height) == ((800, 480) if orientation == "landscape" else (480, 800))
    assert doc.plan.used <= doc.plan.budget
    assert "<html" in doc.html


def test_ages_rendered_in_dutch():
    doc = compose(PERSON_RECORDS, EVENT_RECORDS, RenderOptions(date=dt.date(2027, 3, 20)), "/fonts/")
    assert "wordt 36" in doc.html  # Emma Janssens, born 1991, tomorrow
    today = compose(PERSON_RECORDS, EVENT_RECORDS, RenderOptions(date=dt.date(2027, 3, 21)), "/fonts/")
    assert "36 jaar" in today.html and "Vandaag" in today.html


def test_titles_are_escaped():
    evil = [EventRecord(id=1, title="<script>x</script>", event_type="event", start_date=dt.date(2026, 10, 11))]
    doc = compose([], evil, RenderOptions(date=dt.date(2026, 10, 11)), "/fonts/")
    assert "<script>x" not in doc.html and "&lt;script&gt;" in doc.html


def test_mono_forced_on_color_panel():
    doc = compose([], [], RenderOptions(date=dt.date(2026, 10, 11), profile="WAVESHARE_7_3_SPECTRA6", color_mode="mono"), "/f/")
    assert doc.color_mode == "mono"
    color = compose([], [], RenderOptions(date=dt.date(2026, 10, 11), profile="WAVESHARE_7_3_SPECTRA6"), "/f/")
    assert color.color_mode == "spectra6"


def test_mono_adapter_encoding():
    img = Image.new("RGB", (800, 480), "white")
    img.paste((0, 0, 0), (0, 0, 8, 1))  # first 8 pixels black
    a = Mono1Adapter()
    raw = a.encode(a.quantize(img))
    assert len(raw) == 800 * 480 // 8
    assert raw[0] == 0x00 and raw[1] == 0xFF  # bit set = white


def test_spectra6_adapter_palette_and_encoding():
    img = Image.new("RGB", (800, 480), (255, 255, 255))
    img.putpixel((0, 0), (255, 0, 0))
    img.putpixel((1, 0), (250, 245, 10))  # near yellow
    a = Spectra6Adapter()
    q = a.quantize(img)
    raw = a.encode(q)
    assert len(raw) == 800 * 480 // 2
    assert raw[0] == 0x32  # red (0x3), yellow (0x2)
    assert raw[1] == 0x11  # white, white
    assert set(q.convert("RGB").getdata()) <= {(255, 255, 255), (255, 0, 0), (255, 255, 0)}


def _render(opts):
    async def go():
        import tempfile
        from pathlib import Path

        r = Rasterizer(Path(tempfile.mkdtemp()))
        try:
            return await RenderPipeline(r).render(PERSON_RECORDS, EVENT_RECORDS, opts)
        finally:
            await r.close()

    try:
        return asyncio.run(go())
    except RasterizerUnavailable:
        pytest.skip("Chromium not installed")


@pytest.mark.parametrize("orientation,size", [("landscape", (800, 480)), ("portrait", (480, 800))])
def test_png_render(orientation, size):
    res = _render(RenderOptions(date=dt.date(2026, 10, 11), orientation=orientation))
    preview = Image.open(io.BytesIO(res.preview_png()))
    assert preview.size == size
    device = Image.open(io.BytesIO(res.device_png()))
    assert device.size == (800, 480)  # always the panel's native orientation
    assert len(res.device_raw()) == 48000
    # Something was actually drawn: a reasonable share of black pixels.
    black = sum(1 for p in preview.convert("L").getdata() if p < 128)
    assert 0.02 < black / (size[0] * size[1]) < 0.5
    assert len(res.version) == 16


def test_device_image_rotation_and_flip():
    res = _render(RenderOptions(date=dt.date(2026, 10, 11), orientation="portrait"))
    upright = res.quantized
    normal, flipped = res.device_image(False), res.device_image(True)
    assert normal.size == flipped.size == (800, 480)
    # Flipping is exactly a 180° turn of the normal device image.
    assert flipped.tobytes() == normal.rotate(180).tobytes()
    assert normal.tobytes() == upright.rotate(-90, expand=True).tobytes()
    assert res.device_version(True) != res.device_version(False)
    assert len(res.device_raw(True)) == 48000


def test_rasterizer_stops_when_idle_and_restarts():
    async def go():
        import tempfile
        from pathlib import Path

        r = Rasterizer(Path(tempfile.mkdtemp()), idle_timeout=0.3)
        html = "<html><body style='margin:0;background:#f00'></body></html>"
        try:
            first = await r.render(html, 20, 10)
            assert r.running
            await asyncio.sleep(1.6)
            assert not r.running
            second = await r.render(html, 20, 10)
            assert r.running
            return first, second
        finally:
            await r.close()

    try:
        first, second = asyncio.run(go())
    except RasterizerUnavailable:
        pytest.skip("Chromium not installed")
    assert first == second
    assert Image.open(io.BytesIO(first)).convert("RGB").getpixel((0, 0)) == (255, 0, 0)
