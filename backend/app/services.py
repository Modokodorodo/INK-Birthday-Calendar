"""Application services shared by API routers."""

from __future__ import annotations

import datetime as dt
import zoneinfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from .calendar import EventRecord, PersonRecord, from_orm_event, from_orm_person
from .models import DEFAULT_CATEGORIES, ApplicationSettings, Event, Person
from .rendering.compose import RenderOptions


def get_settings(db: Session) -> ApplicationSettings:
    s = db.get(ApplicationSettings, 1)
    if s is None:
        s = ApplicationSettings(id=1, categories=list(DEFAULT_CATEGORIES))
        db.add(s)
        db.commit()
    return s


def tz_of(settings: ApplicationSettings) -> zoneinfo.ZoneInfo:
    try:
        return zoneinfo.ZoneInfo(settings.timezone)
    except Exception:
        return zoneinfo.ZoneInfo("UTC")


def now_local(settings: ApplicationSettings) -> dt.datetime:
    return dt.datetime.now(tz_of(settings))


def today_local(settings: ApplicationSettings) -> dt.date:
    """'Today' is always the date in the household timezone, not server time."""
    return now_local(settings).date()


def load_records(db: Session) -> tuple[list[PersonRecord], list[EventRecord]]:
    persons = [from_orm_person(p) for p in db.scalars(select(Person))]
    events = [from_orm_event(e) for e in db.scalars(select(Event))]
    return persons, events


def render_options(settings: ApplicationSettings, date: dt.date, **overrides) -> RenderOptions:
    base = RenderOptions(
        date=date,
        profile=settings.display_profile,
        orientation=settings.display_orientation,
        variant=settings.display_theme,
        color_mode=settings.color_mode,
        language=settings.language,
        title=settings.display_title,
        past_days=settings.past_days,
        future_days=settings.future_days,
        max_future_days=settings.max_future_days,
        adaptive=settings.adaptive_window,
        font_scale=settings.font_scale,
        min_font_px=settings.min_font_px,
        show_ages=settings.show_ages,
        leap_day_rule=settings.leap_day_rule,
        holiday_region=settings.holiday_region,
    )
    return base.with_overrides(**overrides)


def next_refresh(settings: ApplicationSettings, now: dt.datetime | None = None) -> dt.datetime:
    """Next scheduled wake-up as an aware datetime in the household timezone.

    Wake-ups are anchored at `daily_refresh_time` and repeat every
    `refresh_interval_minutes` (1440 = once a day). Times are wall-clock times,
    so a 04:00 refresh stays at 04:00 across daylight saving transitions.
    Non-existent local times (spring forward) are resolved by zoneinfo.
    """
    tz = tz_of(settings)
    now = (now or dt.datetime.now(tz)).astimezone(tz)
    hh, mm = (int(x) for x in settings.daily_refresh_time.split(":"))
    interval = max(15, min(1440, settings.refresh_interval_minutes))
    candidates = []
    for day_offset in (-1, 0, 1):
        day = now.date() + dt.timedelta(days=day_offset)
        anchor = dt.datetime.combine(day, dt.time(hh, mm))
        for k in range(0, 1440 // interval + 1):
            wall = anchor + dt.timedelta(minutes=k * interval)
            if wall >= anchor + dt.timedelta(days=1):
                break
            candidates.append(wall.replace(tzinfo=tz))
    future = sorted(c for c in candidates if c > now + dt.timedelta(seconds=30))
    return future[0]


def sleep_seconds_until(target: dt.datetime, now: dt.datetime | None = None) -> int:
    now = now or dt.datetime.now(dt.timezone.utc)
    # Compare in UTC so DST transitions yield the true elapsed duration.
    delta = target.astimezone(dt.timezone.utc) - now.astimezone(dt.timezone.utc)
    return max(60, int(delta.total_seconds()))
