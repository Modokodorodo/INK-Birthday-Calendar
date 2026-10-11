"""Adaptive layout planner, including stress tests for busy days."""

import datetime as dt

import pytest

from app.calendar import EngineOptions, build_timeline, collect_occurrences, plan_layout
from app.calendar.planner import total_height
from app.rendering.variants import VARIANTS

D = dt.date
TODAY = D(2026, 10, 11)
OPTS = EngineOptions(holiday_region="none")


def plan_for(persons, events=(), variant="minimal", orientation="landscape", past=5, future=31, max_future=90,
             adaptive=True, min_font=15):
    v = VARIANTS[variant]
    horizon = max(future, max_future if adaptive else future)
    occ = collect_occurrences(persons, list(events), TODAY - dt.timedelta(days=past), TODAY + dt.timedelta(days=horizon), OPTS)
    groups = build_timeline(occ, TODAY, past, horizon)
    today_count = len(next(g for g in groups if g.offset == 0).entries)
    frame = v.frame(orientation, today_count)
    return plan_layout(
        groups,
        budget=frame["body_h"],
        densities=v.densities(orientation),
        future_days=future,
        max_future_days=horizon,
        adaptive=adaptive,
        min_font_px=min_font,
    )


def many(person, n, month, day, start_id=1):
    return [person(start_id + i, f"Persoon {start_id + i}", month, day) for i in range(n)]


def assert_fits(plan):
    assert plan.used <= plan.budget
    assert total_height(plan.groups, plan.density) == plan.used


def test_few_events_spacious_and_extended(person):
    people = [person(1, "A", 10, 20), person(2, "B", 12, 1)]  # B is 51 days out
    plan = plan_for(people)
    assert plan.density.name == "spacious"
    assert "extend-future" in plan.steps
    assert [e.occ.title for g in plan.upcoming for e in g.entries] == ["A", "B"]
    assert plan.hidden_count == 0
    assert_fits(plan)


def test_no_extension_when_not_adaptive(person):
    plan = plan_for([person(1, "A", 10, 20), person(2, "B", 12, 1)], adaptive=False)
    assert [e.occ.title for g in plan.upcoming for e in g.entries] == ["A"]


def test_many_events_compact_and_shrunk(person):
    people = [person(i, f"P{i}", 10, 12 + i % 28) for i in range(1, 50)]
    plan = plan_for(people)
    assert plan.density.name == "compact"  # 'tight' is below the 15px minimum
    assert "shrink-future" in plan.steps
    assert plan.hidden_count > 0
    # Nearest days are kept: shown upcoming days are a prefix of the timeline.
    shown = [g.group.date for g in plan.upcoming]
    assert shown == sorted(shown) and shown[0] == D(2026, 10, 12)
    assert_fits(plan)


def test_min_font_allows_tighter_density(person):
    people = [person(i, f"P{i}", 10, 12 + i % 28) for i in range(1, 50)]
    assert plan_for(people, min_font=12).density.name == "tight"


def test_min_font_never_violated(person):
    people = [person(i, f"P{i}", 10, 12 + i % 28) for i in range(1, 50)]
    for min_font in (15, 17, 20):
        assert plan_for(people, min_font=min_font).density.font_px >= min_font


@pytest.mark.parametrize("variant", ["minimal", "timeline", "typographic"])
@pytest.mark.parametrize("orientation", ["landscape", "portrait"])
def test_stress_today_never_hidden_silently(person, variant, orientation):
    people = many(person, 60, 10, 11)  # 60 birthdays today
    people += [person(100 + i, f"Morgen {i}", 10, 12) for i in range(5)]
    plan = plan_for(people, variant=variant, orientation=orientation)
    today = plan.today
    assert today is not None
    assert len(today.entries) + today.hidden == 60
    if variant != "typographic":  # C shows today in its own panel
        assert today.hidden > 0 and "truncate-today" in plan.steps
    assert_fits(plan)


def test_past_dropped_before_today(person):
    past = [person(i, f"Vroeger {i}", 10, 6 + i % 5) for i in range(1, 30)]
    today = many(person, 6, 10, 11, start_id=100)
    upcoming = [person(200 + i, f"Straks {i}", 10, 12 + i) for i in range(3)]
    plan = plan_for(past + today + upcoming)
    assert "drop-past" in plan.steps
    assert plan.today.hidden == 0
    assert len(plan.upcoming) >= 2
    assert_fits(plan)


def test_partial_last_group_reports_hidden(person):
    people = many(person, 30, 10, 13)
    plan = plan_for(people)
    last = plan.groups[-1]
    assert last.hidden > 0
    assert len(last.entries) + last.hidden == 30
    assert plan.hidden_count == last.hidden


def test_empty_calendar():
    plan = plan_for([])
    assert len(plan.groups) == 1 and plan.today.entries == []
    assert plan.density.name == "spacious"
