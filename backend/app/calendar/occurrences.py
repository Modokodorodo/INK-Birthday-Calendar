"""Expansion of persons and events into dated occurrences.

The engine works on plain records (`PersonRecord`, `EventRecord`) so it can be
tested without a database. `from_orm_person` / `from_orm_event` adapt models.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Iterable, Optional

from dateutil.rrule import rrulestr

from .dates import annual_date, years_between
from .holidays import holidays_between

# Display priority within one day (lower first).
TYPE_ORDER = {
    "birthday": 0,
    "anniversary": 1,
    "holiday": 2,
    "event": 3,
    "reminder": 4,
    "custom": 5,
    "vacation": 6,
}


@dataclass(frozen=True)
class PersonRecord:
    id: int
    name: str
    birthday_month: int
    birthday_day: int
    birth_year: Optional[int] = None
    show_age: bool = True
    category: Optional[str] = None


@dataclass(frozen=True)
class EventRecord:
    id: int
    title: str
    event_type: str
    start_date: dt.date
    end_date: Optional[dt.date] = None
    all_day: bool = True
    start_time: Optional[dt.time] = None
    recurrence_rule: Optional[str] = None
    related_person_id: Optional[int] = None
    show_anniversary_count: bool = False
    description: Optional[str] = None
    category: Optional[str] = None
    source: str = "manual"


@dataclass(frozen=True)
class Occurrence:
    key: str
    date: dt.date
    end_date: dt.date
    title: str
    event_type: str
    years: Optional[int] = None  # age reached / anniversary count, when shown
    time: Optional[dt.time] = None
    person_id: Optional[int] = None
    event_id: Optional[int] = None
    category: Optional[str] = None
    description: Optional[str] = None
    source: str = "manual"
    origin_date: Optional[dt.date] = field(default=None, compare=False)

    @property
    def is_multi_day(self) -> bool:
        return self.end_date > self.date

    @property
    def duration_days(self) -> int:
        return (self.end_date - self.date).days + 1

    def overlaps(self, start: dt.date, end: dt.date) -> bool:
        return self.date <= end and self.end_date >= start

    def sort_key(self):
        return (
            self.date,
            TYPE_ORDER.get(self.event_type, 9),
            self.time or dt.time(0),
            self.title.lower(),
        )


@dataclass(frozen=True)
class EngineOptions:
    leap_day_rule: str = "feb28"
    show_ages: bool = True
    holiday_region: str = "none"


# --------------------------------------------------------------------------
# Persons


def person_occurrences(
    person: PersonRecord, start: dt.date, end: dt.date, opts: EngineOptions
) -> list[Occurrence]:
    out = []
    for year in range(start.year, end.year + 1):
        day = annual_date(person.birthday_month, person.birthday_day, year, opts.leap_day_rule)
        if not (start <= day <= end):
            continue
        if person.birth_year is not None and year < person.birth_year:
            continue
        age = years_between(person.birth_year, year)
        out.append(
            Occurrence(
                key=f"p{person.id}-{year}",
                date=day,
                end_date=day,
                title=person.name,
                event_type="birthday",
                years=age if (opts.show_ages and person.show_age) else None,
                person_id=person.id,
                category=person.category,
                origin_date=(
                    dt.date(person.birth_year, person.birthday_month, person.birthday_day)
                    if person.birth_year
                    else None
                ),
            )
        )
    return out


# --------------------------------------------------------------------------
# Events


def _parse_rule(rule: str) -> dict[str, str]:
    parts = {}
    for chunk in rule.upper().removeprefix("RRULE:").split(";"):
        if "=" in chunk:
            k, v = chunk.split("=", 1)
            parts[k.strip()] = v.strip()
    return parts


def validate_rule(rule: str) -> None:
    """Raise ValueError when `rule` is not a usable RRULE body."""
    parts = _parse_rule(rule)
    if parts.get("FREQ") not in {"DAILY", "WEEKLY", "MONTHLY", "YEARLY"}:
        raise ValueError("FREQ must be DAILY, WEEKLY, MONTHLY or YEARLY")
    rrulestr(f"RRULE:{rule.upper().removeprefix('RRULE:')}", dtstart=dt.datetime(2000, 1, 1))


def _is_simple_yearly(parts: dict[str, str]) -> bool:
    return parts.get("FREQ") == "YEARLY" and set(parts) <= {"FREQ", "INTERVAL", "UNTIL", "COUNT"}


def _occurrence_starts(ev: EventRecord, start: dt.date, end: dt.date, leap_rule: str):
    """Start dates of an event's occurrences that may overlap [start, end]."""
    duration = ((ev.end_date or ev.start_date) - ev.start_date).days
    search_from = start - dt.timedelta(days=duration)
    if not ev.recurrence_rule:
        yield ev.start_date
        return

    parts = _parse_rule(ev.recurrence_rule)
    if _is_simple_yearly(parts):
        # Own implementation so Feb 29 anniversaries follow the leap-day rule
        # (RFC 5545 would skip non-leap years entirely).
        interval = max(1, int(parts.get("INTERVAL", "1")))
        count = int(parts["COUNT"]) if "COUNT" in parts else None
        until = (
            dt.datetime.strptime(parts["UNTIL"][:8], "%Y%m%d").date() if "UNTIL" in parts else None
        )
        for year in range(max(ev.start_date.year, search_from.year), end.year + 1):
            n = year - ev.start_date.year
            if n % interval:
                continue
            if count is not None and n // interval >= count:
                break
            day = annual_date(ev.start_date.month, ev.start_date.day, year, leap_rule)
            if until and day > until:
                break
            yield day
        return

    rule = rrulestr(
        f"RRULE:{ev.recurrence_rule.upper().removeprefix('RRULE:')}",
        dtstart=dt.datetime.combine(ev.start_date, dt.time()),
    )
    for occ in rule.between(
        dt.datetime.combine(search_from, dt.time()),
        dt.datetime.combine(end, dt.time()),
        inc=True,
    ):
        yield occ.date()


def event_occurrences(
    ev: EventRecord, start: dt.date, end: dt.date, opts: EngineOptions
) -> list[Occurrence]:
    duration = dt.timedelta(days=((ev.end_date or ev.start_date) - ev.start_date).days)
    out = []
    for day in _occurrence_starts(ev, start, end, opts.leap_day_rule):
        if day < ev.start_date:
            continue
        years = None
        if ev.show_anniversary_count and ev.recurrence_rule:
            years = years_between(ev.start_date.year, day.year)
        occ = Occurrence(
            key=f"e{ev.id}-{day.isoformat()}",
            date=day,
            end_date=day + duration,
            title=ev.title,
            event_type=ev.event_type,
            years=years,
            time=None if ev.all_day else ev.start_time,
            person_id=ev.related_person_id,
            event_id=ev.id,
            category=ev.category,
            description=ev.description,
            source=ev.source,
            origin_date=ev.start_date,
        )
        if occ.overlaps(start, end):
            out.append(occ)
    return out


def holiday_occurrences(start: dt.date, end: dt.date, opts: EngineOptions) -> list[Occurrence]:
    return [
        Occurrence(
            key=f"h-{opts.holiday_region}-{day.isoformat()}",
            date=day,
            end_date=day,
            title=name,
            event_type="holiday",
            source=f"holidays:{opts.holiday_region}",
        )
        for day, name in holidays_between(opts.holiday_region, start, end)
    ]


def _norm(text: str) -> str:
    return " ".join(text.lower().split())


def dedupe(occurrences: list[Occurrence]) -> list[Occurrence]:
    """Remove duplicate birthdays and holidays.

    - A birthday event linked to (or named after) a person whose birthday is
      already present on the same day is dropped in favour of the person.
    - A manual/imported holiday with the same name and date as a built-in
      holiday replaces the built-in one.
    """
    person_days = {(o.person_id, o.date) for o in occurrences if o.key.startswith("p")}
    person_names = {(_norm(o.title), o.date) for o in occurrences if o.key.startswith("p")}
    manual_holidays = {
        (_norm(o.title), o.date)
        for o in occurrences
        if o.event_type == "holiday" and not o.key.startswith("h-")
    }
    result = []
    for o in occurrences:
        if o.key.startswith("e") and o.event_type == "birthday":
            if (o.person_id, o.date) in person_days and o.person_id is not None:
                continue
            if any(name in _norm(o.title) for name, day in person_names if day == o.date):
                continue
        if o.key.startswith("h-") and (_norm(o.title), o.date) in manual_holidays:
            continue
        result.append(o)
    return result


def collect_occurrences(
    persons: Iterable[PersonRecord],
    events: Iterable[EventRecord],
    start: dt.date,
    end: dt.date,
    opts: EngineOptions,
) -> list[Occurrence]:
    """All occurrences overlapping [start, end], deduplicated and sorted."""
    occ: list[Occurrence] = []
    for p in persons:
        occ.extend(person_occurrences(p, start, end, opts))
    for ev in events:
        occ.extend(event_occurrences(ev, start, end, opts))
    occ.extend(holiday_occurrences(start, end, opts))
    return sorted(dedupe(occ), key=Occurrence.sort_key)


# --------------------------------------------------------------------------
# ORM adapters


def from_orm_person(p) -> PersonRecord:
    return PersonRecord(
        id=p.id,
        name=p.name,
        birthday_month=p.birthday_month,
        birthday_day=p.birthday_day,
        birth_year=p.date_of_birth.year if p.date_of_birth else None,
        show_age=p.show_age,
        category=p.category,
    )


def from_orm_event(e) -> EventRecord:
    return EventRecord(
        id=e.id,
        title=e.title,
        event_type=e.event_type,
        start_date=e.start_date,
        end_date=e.end_date,
        all_day=e.all_day,
        start_time=e.start_time,
        recurrence_rule=e.recurrence_rule,
        related_person_id=e.related_person_id,
        show_anniversary_count=e.show_anniversary_count,
        description=e.description,
        category=e.category,
        source=e.source,
    )
