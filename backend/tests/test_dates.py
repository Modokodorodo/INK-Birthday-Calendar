import datetime as dt

import pytest

from app.calendar.dates import annual_date, easter_sunday, is_leap, years_between
from app.calendar.holidays import holidays_between


def test_leap_years():
    assert is_leap(2024) and is_leap(2000) and is_leap(2028)
    assert not is_leap(1900) and not is_leap(2026)


@pytest.mark.parametrize(
    "rule,year,expected",
    [
        ("feb28", 2027, dt.date(2027, 2, 28)),
        ("mar1", 2027, dt.date(2027, 3, 1)),
        ("feb28", 2028, dt.date(2028, 2, 29)),
        ("mar1", 2028, dt.date(2028, 2, 29)),
    ],
)
def test_leap_day_rule(rule, year, expected):
    assert annual_date(2, 29, year, rule) == expected


def test_years_between():
    assert years_between(1990, 2026) == 36
    assert years_between(None, 2026) is None
    assert years_between(2026, 2026) is None  # no "0 years"


@pytest.mark.parametrize(
    "year,expected",
    [(2024, dt.date(2024, 3, 31)), (2025, dt.date(2025, 4, 20)), (2026, dt.date(2026, 4, 5)), (2027, dt.date(2027, 3, 28))],
)
def test_easter(year, expected):
    assert easter_sunday(year) == expected


def test_belgian_holidays_2027():
    days = dict(holidays_between("BE", dt.date(2027, 1, 1), dt.date(2027, 12, 31)))
    assert days[dt.date(2027, 3, 29)] == "Paasmaandag"
    assert days[dt.date(2027, 5, 6)] == "O.L.H. Hemelvaart"
    assert days[dt.date(2027, 7, 21)] == "Nationale feestdag"


def test_dutch_kingsday_moves_off_sunday():
    # 27 April 2025 is a Sunday -> Koningsdag on Saturday 26 April.
    days = dict(holidays_between("NL", dt.date(2025, 4, 1), dt.date(2025, 4, 30)))
    assert days[dt.date(2025, 4, 26)] == "Koningsdag"


def test_holidays_span_year_boundary():
    names = [n for _, n in holidays_between("BE", dt.date(2026, 12, 20), dt.date(2027, 1, 5))]
    assert names == ["Kerstmis", "Oudejaarsavond", "Nieuwjaar"]


def test_no_region():
    assert holidays_between("none", dt.date(2026, 1, 1), dt.date(2026, 12, 31)) == []
