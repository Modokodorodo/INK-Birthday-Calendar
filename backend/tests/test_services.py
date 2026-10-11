"""Refresh scheduling across daylight saving transitions."""

import datetime as dt
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from app.services import next_refresh, sleep_seconds_until

TZ = ZoneInfo("Europe/Brussels")


def settings(time="04:00", interval=1440, tz="Europe/Brussels"):
    return SimpleNamespace(timezone=tz, daily_refresh_time=time, refresh_interval_minutes=interval)


def test_daily_refresh_next_day():
    now = dt.datetime(2026, 10, 10, 22, 0, tzinfo=TZ)
    assert next_refresh(settings(), now) == dt.datetime(2026, 10, 11, 4, 0, tzinfo=TZ)


def test_daily_refresh_same_day():
    now = dt.datetime(2026, 10, 10, 2, 0, tzinfo=TZ)
    assert next_refresh(settings(), now) == dt.datetime(2026, 10, 10, 4, 0, tzinfo=TZ)


def test_autumn_dst_keeps_wall_clock_and_sleeps_25h():
    # Clocks go back on 25 Oct 2026 at 03:00 -> 02:00.
    now = dt.datetime(2026, 10, 24, 4, 0, 30, tzinfo=TZ)
    target = next_refresh(settings(), now)
    assert target.hour == 4 and target.date() == dt.date(2026, 10, 25)
    assert sleep_seconds_until(target, now) == 25 * 3600 - 30


def test_spring_dst_sleeps_23h():
    # Clocks go forward on 29 Mar 2026 at 02:00 -> 03:00.
    now = dt.datetime(2026, 3, 28, 4, 0, 30, tzinfo=TZ)
    target = next_refresh(settings(), now)
    assert sleep_seconds_until(target, now) == 23 * 3600 - 30


def test_interval_refresh():
    now = dt.datetime(2026, 10, 10, 11, 0, tzinfo=TZ)
    assert next_refresh(settings("04:00", 360), now) == dt.datetime(2026, 10, 10, 16, 0, tzinfo=TZ)


def test_minimum_sleep():
    now = dt.datetime(2026, 10, 10, 3, 59, 59, tzinfo=TZ)
    target = dt.datetime(2026, 10, 10, 4, 0, tzinfo=TZ)
    assert sleep_seconds_until(target, now) == 60
