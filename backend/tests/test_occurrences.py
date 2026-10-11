import datetime as dt

import pytest

from app.calendar import EngineOptions, collect_occurrences, validate_rule
from app.calendar.occurrences import event_occurrences, person_occurrences

D = dt.date
OPTS = EngineOptions(holiday_region="none")


def test_birthday_age(person):
    occ = person_occurrences(person(year=1991), D(2026, 1, 1), D(2026, 12, 31), OPTS)
    assert len(occ) == 1
    assert occ[0].date == D(2026, 3, 21)
    assert occ[0].years == 35


def test_birthday_without_year_has_no_age(person):
    occ = person_occurrences(person(year=None), D(2026, 1, 1), D(2026, 12, 31), OPTS)
    assert occ[0].years is None


def test_age_hidden_per_person_and_globally(person):
    assert person_occurrences(person(year=1991, show_age=False), D(2026, 1, 1), D(2026, 12, 31), OPTS)[0].years is None
    no_ages = EngineOptions(show_ages=False)
    assert person_occurrences(person(year=1991), D(2026, 1, 1), D(2026, 12, 31), no_ages)[0].years is None


def test_no_birthday_before_birth(person):
    assert person_occurrences(person(year=2027), D(2026, 1, 1), D(2026, 12, 31), OPTS) == []


@pytest.mark.parametrize("rule,expected", [("feb28", D(2027, 2, 28)), ("mar1", D(2027, 3, 1))])
def test_leap_day_birthday_in_common_year(person, rule, expected):
    p = person(month=2, day=29, year=1996)
    occ = person_occurrences(p, D(2027, 1, 1), D(2027, 12, 31), EngineOptions(leap_day_rule=rule))
    assert [o.date for o in occ] == [expected]
    assert occ[0].years == 31


def test_leap_day_birthday_in_leap_year(person):
    occ = person_occurrences(person(month=2, day=29, year=1996), D(2028, 1, 1), D(2028, 12, 31), OPTS)
    assert occ[0].date == D(2028, 2, 29)
    assert occ[0].years == 32


def test_december_january_transition(person):
    people = [person(1, "Oud", 12, 30, 2005), person(2, "Nieuw", 1, 2, 1990)]
    occ = collect_occurrences(people, [], D(2026, 12, 25), D(2027, 1, 10), OPTS)
    assert [(o.title, o.date, o.years) for o in occ] == [
        ("Oud", D(2026, 12, 30), 21),
        ("Nieuw", D(2027, 1, 2), 37),
    ]


def test_yearly_anniversary_count(event):
    ev = event(title="Trouwdag", event_type="anniversary", start=D(2014, 6, 14), rule="FREQ=YEARLY", count=True)
    occ = event_occurrences(ev, D(2026, 1, 1), D(2027, 12, 31), OPTS)
    assert [(o.date, o.years) for o in occ] == [(D(2026, 6, 14), 12), (D(2027, 6, 14), 13)]


def test_yearly_stable_across_years(event):
    ev = event(start=D(2020, 3, 15), rule="FREQ=YEARLY")
    occ = event_occurrences(ev, D(2020, 1, 1), D(2030, 12, 31), OPTS)
    assert [o.date for o in occ] == [D(y, 3, 15) for y in range(2020, 2031)]


def test_yearly_feb29_event_uses_leap_rule(event):
    ev = event(start=D(2024, 2, 29), rule="FREQ=YEARLY")
    occ = event_occurrences(ev, D(2025, 1, 1), D(2025, 12, 31), EngineOptions(leap_day_rule="mar1"))
    assert [o.date for o in occ] == [D(2025, 3, 1)]


def test_yearly_interval_and_count(event):
    ev = event(start=D(2020, 5, 1), rule="FREQ=YEARLY;INTERVAL=2;COUNT=3")
    occ = event_occurrences(ev, D(2019, 1, 1), D(2030, 12, 31), OPTS)
    assert [o.date for o in occ] == [D(2020, 5, 1), D(2022, 5, 1), D(2024, 5, 1)]


def test_monthly_first_tuesday(event):
    ev = event(start=D(2025, 1, 7), rule="FREQ=MONTHLY;BYDAY=1TU")
    occ = event_occurrences(ev, D(2026, 10, 1), D(2026, 12, 31), OPTS)
    assert [o.date for o in occ] == [D(2026, 10, 6), D(2026, 11, 3), D(2026, 12, 1)]


def test_mothers_day_second_sunday_of_may(event):
    ev = event(start=D(2020, 5, 10), rule="FREQ=YEARLY;BYMONTH=5;BYDAY=2SU")
    occ = event_occurrences(ev, D(2026, 1, 1), D(2027, 12, 31), OPTS)
    assert [o.date for o in occ] == [D(2026, 5, 10), D(2027, 5, 9)]


def test_weekly_until(event):
    ev = event(start=D(2026, 12, 2), rule="FREQ=WEEKLY;UNTIL=20261216")
    occ = event_occurrences(ev, D(2026, 11, 1), D(2027, 1, 31), OPTS)
    assert [o.date for o in occ] == [D(2026, 12, 2), D(2026, 12, 9), D(2026, 12, 16)]


def test_multi_day_event_overlapping_window_start(event):
    ev = event(event_type="vacation", start=D(2026, 12, 28), end=D(2027, 1, 3))
    occ = event_occurrences(ev, D(2027, 1, 1), D(2027, 1, 31), OPTS)
    assert len(occ) == 1
    assert (occ[0].date, occ[0].end_date, occ[0].duration_days) == (D(2026, 12, 28), D(2027, 1, 3), 7)


def test_recurring_multi_day_keeps_duration(event):
    ev = event(start=D(2024, 12, 24), end=D(2024, 12, 26), rule="FREQ=YEARLY")
    occ = event_occurrences(ev, D(2026, 12, 1), D(2026, 12, 31), OPTS)
    assert [(o.date, o.end_date) for o in occ] == [(D(2026, 12, 24), D(2026, 12, 26))]


def test_dedupe_birthday_event_for_existing_person(person, event):
    p = person(id=7, name="Emma Janssens", year=1991)
    linked = event(id=1, title="Verjaardag", event_type="birthday", start=D(1991, 3, 21), rule="FREQ=YEARLY", related_person_id=7)
    named = event(id=2, title="Verjaardag Emma Janssens", event_type="birthday", start=D(1991, 3, 21), rule="FREQ=YEARLY")
    occ = collect_occurrences([p], [linked, named], D(2026, 3, 1), D(2026, 3, 31), OPTS)
    assert [o.key for o in occ] == ["p7-2026"]


def test_manual_holiday_replaces_builtin(event):
    manual = event(title="Kerstmis", event_type="holiday", start=D(2026, 12, 25))
    occ = collect_occurrences([], [manual], D(2026, 12, 24), D(2026, 12, 26), EngineOptions(holiday_region="BE"))
    assert [o.key for o in occ] == ["e1-2026-12-25"]


def test_same_day_sorting(person, event):
    people = [person(1, "Zoë", 5, 1), person(2, "Anna", 5, 1)]
    evs = [event(1, "Feest", start=D(2026, 5, 1), all_day=False, start_time=dt.time(19, 0))]
    occ = collect_occurrences(people, evs, D(2026, 5, 1), D(2026, 5, 1), EngineOptions(holiday_region="BE"))
    assert [o.title for o in occ] == ["Anna", "Zoë", "Dag van de Arbeid", "Feest"]


@pytest.mark.parametrize("rule", ["FREQ=YEARLY", "FREQ=WEEKLY;INTERVAL=2", "FREQ=MONTHLY;BYDAY=1TU"])
def test_valid_rules(rule):
    validate_rule(rule)


@pytest.mark.parametrize("rule", ["", "FREQ=HOURLY", "FREQ=WEEKLY;BYDAY=XX", "nonsense"])
def test_invalid_rules(rule):
    with pytest.raises(ValueError):
        validate_rule(rule)
