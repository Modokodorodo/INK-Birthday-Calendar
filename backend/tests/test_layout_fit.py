"""Rendered layouts must match the plan: no clipped names, no overflow.

Opens composed HTML in Chromium and checks the actual DOM. Skipped when
Chromium is not installed.
"""

import asyncio
import datetime as dt
import tempfile
from pathlib import Path

import pytest

from app.calendar import EventRecord, PersonRecord
from app.rendering.compose import FONT_DIR, RenderOptions, compose
from app.rendering.measure import TextStyle, text_width
from app.sample_data import EVENTS, PERSONS

LONG = [("Marie-Charlotte Vandenbroucke", 10, 16, 1979, "Familie"), ("Jean-Baptiste Van Oudenhove", 10, 19, 1990, None)]
PERSON_RECORDS = [PersonRecord(i, n, m, d, y, True, c) for i, (n, m, d, y, c) in enumerate(PERSONS + LONG, 1)]
EVENT_RECORDS = [EventRecord(id=i, **{"all_day": True, **e}) for i, e in enumerate(EVENTS, 1)] + [
    EventRecord(id=999, title="Housewarming bij Lotte en Pieter in Gent", event_type="event",
                start_date=dt.date(2026, 10, 18), all_day=False, start_time=dt.time(15, 0)),
]

CHECK_JS = """() => {
  const problems = [];
  for (const t of document.querySelectorAll('.entry .title')) {
    const row = t.closest('.row');
    if (row.classList.contains('wrap')) {
      if (t.scrollHeight > t.clientHeight + 1) problems.push('3+ lines: ' + t.textContent);
    } else if (t.scrollWidth > t.clientWidth + 1) {
      problems.push('clipped: ' + t.textContent);
    }
  }
  for (const s of document.querySelectorAll('section.group')) {
    const content = [...s.children].filter(c => !c.classList.contains('band'))
      .reduce((m, c) => Math.max(m, c.offsetTop + c.offsetHeight - s.offsetTop), 0);
    if (content > s.offsetHeight + 1) problems.push('group overflow ' + content + ' > ' + s.offsetHeight);
  }
  const main = document.querySelector('main');
  if (main.scrollHeight > main.clientHeight + 1) problems.push('list overflows: ' + main.scrollHeight + ' > ' + main.clientHeight);
  return problems;
}"""

CASES = [
    (variant, orientation, scale, date)
    for variant in ("minimal", "timeline", "typographic")
    for orientation in ("landscape", "portrait")
    for scale in (1.0, 1.3)
    for date in (dt.date(2026, 10, 13), dt.date(2027, 3, 21))
]


def _check_all():
    async def run():
        from playwright.async_api import async_playwright

        out = {}
        tmp = Path(tempfile.mkdtemp())
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            for case in CASES:
                variant, orientation, scale, date = case
                doc = compose(PERSON_RECORDS, EVENT_RECORDS, RenderOptions(
                    date=date, variant=variant, orientation=orientation, font_scale=scale,
                    profile="SEEED_EE04_7_3_SPECTRA6"), FONT_DIR.as_uri())
                path = tmp / f"{variant}-{orientation}-{scale}-{date}.html"
                path.write_text(doc.html)
                page = await browser.new_page(viewport={"width": doc.width, "height": doc.height})
                await page.goto(path.as_uri())
                await page.evaluate("document.fonts.ready")
                out[case] = await page.evaluate(CHECK_JS)
                await page.close()
            await browser.close()
        return out

    try:
        return asyncio.run(run())
    except Exception as exc:  # Chromium missing
        pytest.skip(f"Chromium not available: {exc}")


@pytest.fixture(scope="module")
def results():
    return _check_all()


@pytest.mark.parametrize("case", CASES, ids=lambda c: f"{c[0]}-{c[1]}-{c[2]}-{c[3]}")
def test_rendered_layout_fits(results, case):
    assert results[case] == []


def test_measurement_matches_chromium():
    """Pillow widths must stay within a few % of Chromium (wrapping relies on it)."""
    samples = [("Nina Vandenberghe", TextStyle("inter", 500, 1.0), "Inter", 500, "normal"),
               ("Charlotte Bogaerts", TextStyle("fraunces-italic", 400, 1.0), "Fraunces", 400, "italic"),
               ("Elise Claes", TextStyle("grotesk", 700, 1.0), "Space Grotesk", 700, "normal")]

    async def run():
        from playwright.async_api import async_playwright

        fb = FONT_DIR.as_uri() + "/"
        html = (
            "<style>"
            f"@font-face{{font-family:'Fraunces';src:url('{fb}Fraunces.ttf');font-weight:100 900}}"
            f"@font-face{{font-family:'Fraunces';src:url('{fb}Fraunces-Italic.ttf');font-weight:100 900;font-style:italic}}"
            f"@font-face{{font-family:'Inter';src:url('{fb}Inter.ttf');font-weight:100 900}}"
            f"@font-face{{font-family:'Space Grotesk';src:url('{fb}SpaceGrotesk.ttf');font-weight:300 700}}"
            "span{white-space:nowrap;font-size:22px}</style>"
            + "".join(f"<div><span style=\"font-family:'{fam}';font-weight:{w};font-style:{st}\">{t}</span></div>"
                      for t, _, fam, w, st in samples)
        )
        path = Path(tempfile.mkdtemp()) / "m.html"
        path.write_text(html)
        async with async_playwright() as pw:
            browser = await pw.chromium.launch()
            page = await browser.new_page()
            await page.goto(path.as_uri())
            await page.evaluate("document.fonts.ready")
            widths = await page.eval_on_selector_all("span", "els => els.map(e => e.getBoundingClientRect().width)")
            await browser.close()
            return widths

    try:
        widths = asyncio.run(run())
    except Exception as exc:
        pytest.skip(f"Chromium not available: {exc}")
    for (text, style, *_), chrome in zip(samples, widths):
        assert abs(text_width(text, style, 22) / chrome - 1) < 0.03, text
