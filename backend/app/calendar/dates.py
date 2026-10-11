"""Date helpers: leap years, annual dates and Easter."""

from __future__ import annotations

import calendar
import datetime as dt

# How a February 29 date is celebrated in non-leap years.
LEAP_DAY_RULES = ("feb28", "mar1")


def is_leap(year: int) -> bool:
    return calendar.isleap(year)


def annual_date(month: int, day: int, year: int, leap_rule: str = "feb28") -> dt.date:
    """The date an annual (birthday/anniversary) observance falls on in `year`.

    February 29 is moved to February 28 or March 1 in non-leap years depending
    on `leap_rule`. Any other invalid day is clamped to the last day of month.
    """
    if month == 2 and day == 29 and not is_leap(year):
        return dt.date(year, 3, 1) if leap_rule == "mar1" else dt.date(year, 2, 28)
    last = calendar.monthrange(year, month)[1]
    return dt.date(year, month, min(day, last))


def years_between(origin_year: int | None, year: int) -> int | None:
    """Completed years at the annual observance in `year` (None if unknown)."""
    if origin_year is None:
        return None
    n = year - origin_year
    return n if n > 0 else None


def easter_sunday(year: int) -> dt.date:
    """Gregorian Easter Sunday (anonymous Gregorian algorithm)."""
    a = year % 19
    b, c = divmod(year, 100)
    d, e = divmod(b, 4)
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    ll = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * ll) // 451
    month, day = divmod(h + ll - 7 * m + 114, 31)
    return dt.date(year, month, day + 1)


def daterange(start: dt.date, end: dt.date):
    cur = start
    while cur <= end:
        yield cur
        cur += dt.timedelta(days=1)
