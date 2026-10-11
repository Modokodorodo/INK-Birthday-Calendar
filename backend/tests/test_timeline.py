import datetime as dt

from app.calendar import EngineOptions, build_timeline, collect_occurrences

D = dt.date
OPTS = EngineOptions(holiday_region="none")


def test_today_group_always_present():
    groups = build_timeline([], D(2026, 10, 11), 5, 31)
    assert len(groups) == 1 and groups[0].offset == 0 and groups[0].entries == []


def test_window_bounds(person):
    today = D(2026, 10, 11)
    people = [person(1, "Te vroeg", 10, 5), person(2, "Begin", 10, 6), person(3, "Eind", 11, 11), person(4, "Te laat", 11, 12)]
    occ = collect_occurrences(people, [], D(2026, 10, 1), D(2026, 11, 30), OPTS)
    groups = build_timeline(occ, today, 5, 31)
    titles = [e.occ.title for g in groups for e in g.entries]
    assert titles == ["Begin", "Eind"]


def test_multi_day_event_appears_once(event):
    today = D(2026, 10, 25)
    ev = event(event_type="vacation", start=D(2026, 10, 23), end=D(2026, 10, 27))
    occ = collect_occurrences([], [ev], today - dt.timedelta(days=5), today + dt.timedelta(days=31), OPTS)
    groups = build_timeline(occ, today, 5, 31)
    placed = [(g.offset, e.ongoing, e.day_index) for g in groups for e in g.entries]
    assert placed == [(0, True, 3)]  # under today, as day 3 of 5


def test_multi_day_started_before_window(event):
    today = D(2026, 10, 25)
    ev = event(event_type="vacation", start=D(2026, 10, 10), end=D(2026, 10, 22))
    occ = collect_occurrences([], [ev], today - dt.timedelta(days=5), today, OPTS)
    groups = build_timeline(occ, today, 5, 31)
    past = [g for g in groups if g.offset < 0]
    assert len(past) == 1 and past[0].date == D(2026, 10, 20) and past[0].entries[0].ongoing


def test_future_multi_day_at_start_date(event):
    today = D(2026, 10, 11)
    ev = event(event_type="vacation", start=D(2026, 10, 23), end=D(2026, 10, 25))
    occ = collect_occurrences([], [ev], today, today + dt.timedelta(days=31), OPTS)
    groups = build_timeline(occ, today, 5, 31)
    assert [g.date for g in groups] == [today, D(2026, 10, 23)]
