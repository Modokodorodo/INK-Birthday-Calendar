"""Display simulator: previews, presets and option lists.

Previews go through exactly the same pipeline as device images
(compose -> rasterize -> panel adapter); only the final output differs.
"""

import datetime as dt
import zoneinfo
from collections import Counter
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..calendar import EngineOptions, collect_occurrences
from ..calendar.dates import is_leap
from ..calendar.holidays import HOLIDAY_REGIONS
from ..db import get_db
from ..rendering.compose import compose
from ..rendering.i18n import LANGUAGES
from ..rendering.profiles import PROFILES
from ..rendering.rasterizer import RasterizerUnavailable
from ..rendering.variants import VARIANTS
from ..services import get_settings, load_records, render_options, today_local

router = APIRouter(tags=["display"], dependencies=[Depends(require_admin)])


class PreviewParams:
    def __init__(
        self,
        date: dt.date | None = None,
        variant: Literal["minimal", "timeline", "typographic"] | None = None,
        orientation: Literal["landscape", "portrait"] | None = None,
        profile: str | None = Query(default=None, max_length=40),
        color_mode: Literal["auto", "mono"] | None = None,
        look: Literal["exact", "paper"] = "exact",
        dither: bool = False,
        font_scale: float | None = Query(default=None, ge=0.8, le=1.3),
        past_days: int | None = Query(default=None, ge=0, le=14),
        future_days: int | None = Query(default=None, ge=1, le=120),
    ):
        if profile is not None and profile not in PROFILES:
            raise HTTPException(422, "Onbekend schermprofiel")
        self.date = date
        self.look = look
        self.dither = dither
        self.overrides = dict(
            variant=variant,
            orientation=orientation,
            profile=profile,
            color_mode=color_mode,
            font_scale=font_scale,
            past_days=past_days,
            future_days=future_days,
        )


def _options(db: Session, p: PreviewParams):
    settings = get_settings(db)
    return render_options(settings, p.date or today_local(settings), **p.overrides)


@router.get("/api/preview", responses={200: {"content": {"image/png": {}}}})
async def preview(
    request: Request,
    p: PreviewParams = Depends(),
    download: bool = False,
    db: Session = Depends(get_db),
):
    opts = _options(db, p)
    persons, events = load_records(db)
    try:
        result = await request.app.state.pipeline.render(persons, events, opts, dither=p.dither)
    except RasterizerUnavailable as exc:
        raise HTTPException(503, str(exc)) from None
    headers = {"Cache-Control": "no-store", "X-Layout-Density": result.document.plan.density.name}
    if download:
        name = f"ink-{opts.variant}-{opts.orientation}-{opts.date.isoformat()}.png"
        headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return Response(result.preview_png(p.look), media_type="image/png", headers=headers)


@router.get("/api/preview/plan")
def preview_plan(p: PreviewParams = Depends(), db: Session = Depends(get_db)):
    """Layout decisions for the simulator's info panel (no rasterization)."""
    opts = _options(db, p)
    persons, events = load_records(db)
    doc = compose(persons, events, opts, "/fonts/")
    plan = doc.plan
    return {
        "date": opts.date,
        "width": doc.width,
        "height": doc.height,
        "color_mode": doc.color_mode,
        "density": plan.density.name,
        "font_px": plan.density.font_px,
        "steps": plan.steps,
        "used": plan.used,
        "budget": plan.budget,
        "hidden_count": plan.hidden_count,
        "window_end": plan.window_end,
        "days": [
            {"date": g.group.date, "relation": g.relation, "shown": len(g.entries), "hidden": g.hidden}
            for g in plan.groups
        ],
    }


@router.get("/api/preview/html", response_class=HTMLResponse)
def preview_html(p: PreviewParams = Depends(), db: Session = Depends(get_db)):
    """The raw layout HTML (useful when designing templates)."""
    persons, events = load_records(db)
    return compose(persons, events, _options(db, p), "/fonts/").html


@router.get("/api/display/options")
def display_options():
    return {
        "profiles": [
            {
                "key": p.key,
                "label": p.label,
                "width": p.width,
                "height": p.height,
                "color_mode": p.color_mode,
                "description": p.description,
            }
            for p in PROFILES.values()
        ],
        "variants": [
            {"key": v.key, "label": v.label, "description": v.description} for v in VARIANTS.values()
        ],
        "holiday_regions": [{"key": k, "label": v} for k, v in HOLIDAY_REGIONS.items()],
        "languages": [{"key": k, "label": v} for k, v in LANGUAGES.items()],
        "timezones": sorted(
            tz for tz in zoneinfo.available_timezones() if "/" in tz and not tz.startswith(("Etc/", "SystemV/"))
        ),
    }


@router.get("/api/display/presets")
def presets(db: Session = Depends(get_db)):
    """Interesting dates for the simulator."""
    settings = get_settings(db)
    today = today_local(settings)
    persons, events = load_records(db)
    horizon = today + dt.timedelta(days=366)
    occ = collect_occurrences(
        persons,
        events,
        today,
        horizon + dt.timedelta(days=settings.future_days),
        EngineOptions(
            leap_day_rule=settings.leap_day_rule,
            show_ages=settings.show_ages,
            holiday_region=settings.holiday_region,
        ),
    )
    per_day = Counter(o.date for o in occ)
    birthdays = Counter(o.date for o in occ if o.event_type == "birthday")

    def next_date(month: int, day: int) -> dt.date:
        year = today.year
        while True:
            if month == 2 and day == 29 and not is_leap(year):
                year += 1
                continue
            d = dt.date(year, month, day)
            if d >= today:
                return d
            year += 1

    out = [
        {"key": "today", "label": "Vandaag", "date": today},
        {"key": "christmas", "label": "Kerstmis", "date": next_date(12, 25)},
        {"key": "newyear", "label": "1 januari", "date": next_date(1, 1)},
        {"key": "leapday", "label": "29 februari", "date": next_date(2, 29)},
    ]
    if birthdays:
        busiest = max(birthdays, key=lambda d: (birthdays[d], per_day[d], -d.toordinal()))
        out.append(
            {"key": "busy", "label": f"Drukste dag ({birthdays[busiest]} verjaardagen)", "date": busiest}
        )
    # Quietest: fewest occurrences in the visible window around the day.
    window = settings.future_days
    best, best_count = None, None
    for i in range(0, 366, 3):
        d = today + dt.timedelta(days=i)
        count = sum(
            per_day[d + dt.timedelta(days=k)] for k in range(-settings.past_days, window + 1)
        )
        if best_count is None or count < best_count:
            best, best_count = d, count
    if best is not None:
        out.append({"key": "quiet", "label": "Rustigste periode", "date": best})
    return out
