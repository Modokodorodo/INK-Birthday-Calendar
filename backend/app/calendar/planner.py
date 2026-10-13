"""Adaptive layout planner.

Decides *what* goes on the display and at which density, given the available
body height and the row metrics of the active layout variant. Because every row
in the HTML templates has a fixed height taken from the same `Density` metrics,
the plan is exact and can be unit-tested without a browser.

Rows are one or two lines high: a `LinesFn` (supplied by the renderer, which
measures text with the real fonts) says per entry and density whether a long
title needs a second line. Day groups may have a date header above their rows
(portrait layouts) or a date column beside them (landscape layouts).

Strategy (also documented in ARCHITECTURE.md):

1. Try densities from most spacious to most compact (skipping densities whose
   font is below the minimum readable size). Use the first density where the
   past window, today and the configured future window all fit.
   With `adaptive` enabled, fill any remaining space with upcoming days beyond
   the configured window (up to `max_future_days`).
2. Nothing fits even at the most compact density: keep the past window and
   today, and shrink the future window (show the nearest upcoming days first;
   the last visible day may be partial with a "+N meer" row).
3. If fewer than `min_upcoming_groups` upcoming days would remain visible, drop
   past days, oldest first.
4. If today alone does not fit, show as many of today's entries as possible plus
   an explicit "+N meer vandaag" row. Today's entries are never hidden silently.

Entries that do not fit inside the configured window are counted in
`LayoutPlan.hidden_count` so the footer can mention them.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Callable

from .timeline import DayGroup, TimelineEntry


@dataclass(frozen=True)
class Density:
    name: str
    font_px: float  # body text size, checked against the minimum readable size
    item_h: int  # one past/upcoming entry row
    today_item_h: int  # one entry row in today's block
    group_min_h: int  # minimum height of a past/upcoming day group
    today_min_h: int  # minimum height of the today block
    group_gap: int  # vertical space between day groups
    section_gap: int  # extra space between past / today / upcoming sections
    today_pad: int = 0  # vertical padding above and below the today block
    header_h: int = 0  # date header above a past/upcoming group (0 = date column)
    today_header_h: int = 0  # header above today's rows
    wrap_h: int = 0  # extra height of a two-line past/upcoming row (0 = never wrap)
    today_wrap_h: int = 0  # extra height of a two-line row in today's block

    def scaled(self, factor: float) -> "Density":
        if factor == 1:
            return self
        r = lambda v: int(round(v * factor))  # noqa: E731
        return Density(
            name=self.name,
            font_px=self.font_px * factor,
            item_h=r(self.item_h),
            today_item_h=r(self.today_item_h),
            group_min_h=r(self.group_min_h),
            today_min_h=r(self.today_min_h),
            group_gap=r(self.group_gap),
            section_gap=r(self.section_gap),
            today_pad=r(self.today_pad),
            header_h=r(self.header_h),
            today_header_h=r(self.today_header_h),
            wrap_h=r(self.wrap_h),
            today_wrap_h=r(self.today_wrap_h),
        )


@dataclass
class PlannedGroup:
    group: DayGroup
    entries: list[TimelineEntry]
    hidden: int = 0  # entries of this day not shown ("+N meer" row)

    @property
    def relation(self) -> str:
        return self.group.relation

    @property
    def rows(self) -> int:
        return max(1, len(self.entries) + (1 if self.hidden else 0))


@dataclass
class LayoutPlan:
    density: Density
    groups: list[PlannedGroup]
    budget: int
    used: int
    hidden_count: int = 0  # entries inside the configured window not shown
    window_end: dt.date | None = None  # last day shown or considered
    steps: list[str] = field(default_factory=list)

    @property
    def past(self) -> list[PlannedGroup]:
        return [g for g in self.groups if g.relation == "past"]

    @property
    def today(self) -> PlannedGroup | None:
        return next((g for g in self.groups if g.relation == "today"), None)

    @property
    def upcoming(self) -> list[PlannedGroup]:
        return [g for g in self.groups if g.relation == "future"]


# (entry, relation, density) -> 1 or 2 lines
LinesFn = Callable[[TimelineEntry, str, Density], int]


def _one_line(_entry: TimelineEntry, _relation: str, _d: Density) -> int:
    return 1


def entry_height(entry: TimelineEntry, relation: str, d: Density, lines_fn: LinesFn = _one_line) -> int:
    if relation == "today":
        base, extra = d.today_item_h, d.today_wrap_h
    else:
        base, extra = d.item_h, d.wrap_h
    return base + (extra if extra and lines_fn(entry, relation, d) > 1 else 0)


def group_height(pg: PlannedGroup, d: Density, lines_fn: LinesFn = _one_line) -> int:
    today = pg.relation == "today"
    row_h = d.today_item_h if today else d.item_h
    body = sum(entry_height(e, pg.relation, d, lines_fn) for e in pg.entries)
    if pg.hidden or not pg.entries:
        body += row_h  # "+N meer" row, or the "nothing planned" row
    if today:
        return d.today_header_h + max(d.today_min_h, body) + 2 * d.today_pad
    return d.header_h + max(d.group_min_h, body)


def group_margins(groups: list[PlannedGroup], d: Density) -> list[int]:
    """Space above each group (templates use these exact values)."""
    margins = []
    for i, g in enumerate(groups):
        if i == 0:
            margins.append(0)
        else:
            changed = groups[i - 1].relation != g.relation
            margins.append(d.group_gap + (d.section_gap if changed else 0))
    return margins


def total_height(groups: list[PlannedGroup], d: Density, lines_fn: LinesFn = _one_line) -> int:
    return sum(group_height(g, d, lines_fn) for g in groups) + sum(group_margins(groups, d))


def _full(g: DayGroup) -> PlannedGroup:
    return PlannedGroup(group=g, entries=list(g.entries))


def _fill(fixed: list[PlannedGroup], candidates: list[DayGroup], d: Density, budget: int, lines_fn: LinesFn):
    """Append candidate groups in order while they fit; last one may be partial."""
    out = list(fixed)
    for g in candidates:
        whole = _full(g)
        if total_height(out + [whole], d, lines_fn) <= budget:
            out.append(whole)
            continue
        for k in range(len(g.entries) - 1, 0, -1):
            part = PlannedGroup(group=g, entries=g.entries[:k], hidden=len(g.entries) - k)
            if total_height(out + [part], d, lines_fn) <= budget:
                out.append(part)
                break
        break
    return out


def plan_layout(
    groups: list[DayGroup],
    *,
    budget: int,
    densities: list[Density],
    future_days: int,
    max_future_days: int,
    adaptive: bool = True,
    min_font_px: float = 0,
    min_upcoming_groups: int = 2,
    lines_fn: LinesFn = _one_line,
) -> LayoutPlan:
    # Measuring text is comparatively expensive: cache per entry and density.
    cache: dict[tuple[int, str, str], int] = {}

    def lines(entry: TimelineEntry, relation: str, d: Density) -> int:
        key = (id(entry), relation, d.name)
        if key not in cache:
            cache[key] = lines_fn(entry, relation, d)
        return cache[key]

    def height(planned: list[PlannedGroup], d: Density) -> int:
        return total_height(planned, d, lines)

    usable = [d for d in densities if d.font_px >= min_font_px]
    if not usable:  # never shrink below the minimum: use the largest available
        usable = [max(densities, key=lambda d: d.font_px)]

    past = [g for g in groups if g.offset < 0]
    today_group = next((g for g in groups if g.offset == 0), None)
    if today_group is None:
        raise ValueError("timeline must contain today's group")
    base_future = [g for g in groups if 0 < g.offset <= future_days]
    extra_future = [g for g in groups if future_days < g.offset <= max_future_days]
    in_window = sum(len(g.entries) for g in base_future)

    def finish(d: Density, planned: list[PlannedGroup], steps: list[str]) -> LayoutPlan:
        shown_future = sum(
            len(pg.entries) for pg in planned if pg.relation == "future" and pg.group.offset <= future_days
        )
        last = planned[-1].group.date if planned else today_group.date
        return LayoutPlan(
            density=d,
            groups=planned,
            budget=budget,
            used=height(planned, d),
            hidden_count=max(0, in_window - shown_future),
            window_end=last,
            steps=steps,
        )

    # Step 1: everything in the configured window fits at some density.
    for d in usable:
        planned = [_full(g) for g in past] + [_full(today_group)] + [_full(g) for g in base_future]
        if height(planned, d) <= budget:
            steps = [f"density:{d.name}"]
            if adaptive and extra_future:
                extended = _fill(planned, extra_future, d, budget, lines)
                # Only whole extra days: a partial day beyond the window is noise.
                if extended and extended[-1].hidden:
                    extended = extended[:-1]
                if len(extended) > len(planned):
                    steps.append("extend-future")
                planned = extended
            return finish(d, planned, steps)

    d = usable[-1]
    steps = [f"density:{d.name}", "shrink-future"]
    today_pg = _full(today_group)
    needed_future = [_full(g) for g in base_future[:min_upcoming_groups]]

    # Step 3: drop past days (oldest first) until today + a few upcoming fit.
    kept_past = list(past)
    while kept_past and height([_full(g) for g in kept_past] + [today_pg] + needed_future, d) > budget:
        kept_past.pop(0)
    if len(kept_past) < len(past):
        steps.append("drop-past")
    fixed = [_full(g) for g in kept_past] + [today_pg]

    # Step 4: today alone too tall -> truncate with an explicit "+N meer" row.
    if height(fixed, d) > budget:
        steps.append("truncate-today")
        entries = today_group.entries
        k = len(entries)
        while k > 1:
            k -= 1
            trial = PlannedGroup(group=today_group, entries=entries[:k], hidden=len(entries) - k)
            if height([trial], d) <= budget:
                break
        return finish(d, [PlannedGroup(today_group, entries[:k], len(entries) - k)], steps)

    # Step 2: nearest upcoming days first, as many as fit.
    return finish(d, _fill(fixed, base_future, d, budget, lines), steps)
