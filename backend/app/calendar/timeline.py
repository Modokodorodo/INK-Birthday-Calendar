"""Rolling timeline: occurrences grouped per day relative to "today".

Placement rules for multi-day events (e.g. vacations):
- ongoing today (started before today, ends today or later) -> today's group
- started inside the past window -> the start date (past section)
- started before the past window, ended inside it -> first day of the window
- starts in the future -> its start date
Each occurrence therefore appears exactly once on the timeline.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

from .occurrences import Occurrence


@dataclass
class TimelineEntry:
    occ: Occurrence
    ongoing: bool = False  # multi-day event that started before this day
    day_index: int = 1  # 1-based day within a multi-day event


@dataclass
class DayGroup:
    date: dt.date
    offset: int  # days relative to today
    entries: list[TimelineEntry] = field(default_factory=list)

    @property
    def relation(self) -> str:
        return "past" if self.offset < 0 else "today" if self.offset == 0 else "future"


def build_timeline(
    occurrences: list[Occurrence], today: dt.date, past_days: int, future_days: int
) -> list[DayGroup]:
    """Group occurrences into days in [today - past_days, today + future_days].

    Today's group is always present (possibly empty); other days only when they
    contain entries.
    """
    window_start = today - dt.timedelta(days=past_days)
    window_end = today + dt.timedelta(days=future_days)
    groups: dict[dt.date, DayGroup] = {
        today: DayGroup(date=today, offset=0),
    }
    for occ in occurrences:
        if not occ.overlaps(window_start, window_end):
            continue
        if occ.date < today <= occ.end_date:
            day, ongoing = today, True
        elif occ.date < window_start:
            day, ongoing = window_start, True
        else:
            day, ongoing = occ.date, False
        group = groups.setdefault(day, DayGroup(date=day, offset=(day - today).days))
        group.entries.append(
            TimelineEntry(occ=occ, ongoing=ongoing, day_index=(day - occ.date).days + 1)
        )
    for group in groups.values():
        # Ongoing multi-day entries go after the day's own events.
        group.entries.sort(key=lambda e: (e.ongoing, e.occ.sort_key()[1:]))
    return [groups[d] for d in sorted(groups)]
