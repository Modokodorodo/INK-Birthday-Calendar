"""Compose a display document: engine -> timeline -> plan -> HTML.

This is the single rendering path shared by the browser simulator and the
device image endpoint.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field, replace
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import Markup

from ..calendar import (
    EngineOptions,
    EventRecord,
    LayoutPlan,
    PersonRecord,
    PlannedGroup,
    build_timeline,
    collect_occurrences,
    plan_layout,
)
from ..calendar.planner import group_height, group_margins
from .i18n import Formatter
from .profiles import effective_color_mode, get_profile
from .variants import get_variant

TEMPLATE_DIR = Path(__file__).parent / "templates"
FONT_DIR = Path(__file__).parent / "fonts"

_env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "j2"]),
    trim_blocks=True,
    lstrip_blocks=True,
)

# Small geometric type markers, legible at 1-bit and ~12 px.
ICONS = {
    "birthday": '<circle cx="8" cy="8" r="5.5"/>',
    "anniversary": '<path d="M8 14 L2.2 8.1 A3.3 3.3 0 0 1 8 4 A3.3 3.3 0 0 1 13.8 8.1 Z"/>',
    "holiday": '<path d="M8 1.5 L9.9 6 L14.6 6.3 L11 9.4 L12.1 14 L8 11.5 L3.9 14 L5 9.4 L1.4 6.3 L6.1 6 Z"/>',
    "vacation": '<path d="M8 2.5 L14.5 13.5 L1.5 13.5 Z"/>',
    "event": '<rect x="3" y="3" width="10" height="10"/>',
    "reminder": '<circle cx="8" cy="8" r="4.6" fill="none" stroke="currentColor" stroke-width="2.2"/>',
    "custom": '<path d="M8 1.8 L14.2 8 L8 14.2 L1.8 8 Z"/>',
}

# Spectra 6 accent per event type (mono maps everything to black).
TYPE_COLORS = {
    "birthday": "red",
    "anniversary": "red",
    "holiday": "blue",
    "vacation": "green",
    "event": "black",
    "reminder": "blue",
    "custom": "black",
}


def icon_svg(event_type: str) -> Markup:
    body = ICONS.get(event_type, ICONS["event"])
    return Markup(
        f'<svg class="ic" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">{body}</svg>'
    )


@dataclass
class RenderOptions:
    date: dt.date
    profile: str = "TRMNL_OG"
    orientation: str = "landscape"
    variant: str = "minimal"
    color_mode: str = "auto"  # "auto" (panel default) or "mono"
    language: str = "nl"
    title: str = "INK Calendar"
    past_days: int = 5
    future_days: int = 31
    max_future_days: int = 90
    adaptive: bool = True
    font_scale: float = 1.0
    min_font_px: float = 15
    show_ages: bool = True
    leap_day_rule: str = "feb28"
    holiday_region: str = "BE"
    generated_at: dt.datetime | None = field(default=None, compare=False)

    def with_overrides(self, **kw) -> "RenderOptions":
        return replace(self, **{k: v for k, v in kw.items() if v is not None})


@dataclass
class DisplayDocument:
    html: str
    width: int
    height: int
    color_mode: str
    plan: LayoutPlan
    context: dict

    @property
    def is_portrait(self) -> bool:
        return self.height > self.width


def _entry_vm(entry, group_offset: int, fmt: Formatter, color: bool) -> dict:
    o = entry.occ
    detail = None
    if o.years:
        if o.event_type == "birthday":
            key = "age_future" if group_offset > 0 else "age_today" if group_offset == 0 else "age_past"
            detail = fmt.t(key, n=o.years)
        else:
            detail = fmt.t("years", n=o.years)
    span = None
    if o.is_multi_day:
        if entry.ongoing and group_offset == 0:
            span = fmt.t("day_of", i=entry.day_index, n=o.duration_days)
        elif entry.ongoing:
            span = fmt.t("until", date=fmt.short_date(o.end_date))
        else:
            span = fmt.range(o.date, o.end_date)
    return {
        "title": o.title,
        "type": o.event_type,
        "icon": icon_svg(o.event_type),
        "detail": detail,
        "span": span,
        "time": o.time.strftime("%H:%M") if o.time else None,
        "color": TYPE_COLORS.get(o.event_type, "black") if color else "black",
        "ongoing": entry.ongoing,
    }


def _group_vm(pg: PlannedGroup, height: int, margin: int, fmt: Formatter, color: bool) -> dict:
    g = pg.group
    rel_label = fmt.relative(g.offset)
    return {
        "date": g.date,
        "offset": g.offset,
        "relation": pg.relation,
        "day": g.date.day,
        "weekday": fmt.weekday_short(g.date),
        "weekday_long": fmt.weekday(g.date),
        "month": fmt.month_short(g.date),
        "label": rel_label or f"{fmt.weekday_short(g.date)} {fmt.short_date(g.date)}",
        "relative": rel_label,
        "in_days": fmt.t("in_days", n=g.offset) if g.offset > 1 else None,
        "entries": [_entry_vm(e, g.offset, fmt, color) for e in pg.entries],
        "hidden": pg.hidden,
        "more": (fmt.t("more_today" if g.offset == 0 else "more", n=pg.hidden) if pg.hidden else None),
        "height": height,
        "margin": margin,
    }


def _today_panel(today_group, variant, frame: dict, orientation: str, scale: float, fmt: Formatter, color: bool):
    """Fit today's entries into a dedicated panel (variant C)."""
    spec = variant.today_panel[orientation]
    row_h = int(round(spec["row_h"] * scale))
    max_rows = max(1, frame["rows_h"] // row_h)
    entries = today_group.entries
    hidden = 0
    if len(entries) > max_rows:
        hidden = len(entries) - (max_rows - 1)
        entries = entries[: max_rows - 1]
    return {
        "entries": [_entry_vm(e, 0, fmt, color) for e in entries],
        "hidden": hidden,
        "more": fmt.t("more_today", n=hidden) if hidden else None,
        "row_h": row_h,
        "font": round(spec["font"] * scale, 1),
    }


def compose(
    persons: list[PersonRecord], events: list[EventRecord], opts: RenderOptions, font_base: str
) -> DisplayDocument:
    profile = get_profile(opts.profile)
    variant = get_variant(opts.variant)
    orientation = "portrait" if opts.orientation == "portrait" else "landscape"
    width, height = profile.size(orientation)
    color_mode = effective_color_mode(profile, opts.color_mode)
    color = color_mode == "spectra6"
    fmt = Formatter(opts.language)
    today = opts.date

    horizon = max(opts.future_days, opts.max_future_days if opts.adaptive else opts.future_days)
    occurrences = collect_occurrences(
        persons,
        events,
        today - dt.timedelta(days=opts.past_days),
        today + dt.timedelta(days=horizon),
        EngineOptions(
            leap_day_rule=opts.leap_day_rule,
            show_ages=opts.show_ages,
            holiday_region=opts.holiday_region,
        ),
    )
    groups = build_timeline(occurrences, today, opts.past_days, horizon)
    today_count = len(next(g for g in groups if g.offset == 0).entries)
    frame = variant.frame(orientation, today_count, opts.font_scale)
    densities = variant.densities(orientation, opts.font_scale)
    plan = plan_layout(
        groups,
        budget=frame["body_h"],
        densities=densities,
        future_days=opts.future_days,
        max_future_days=horizon,
        adaptive=opts.adaptive,
        min_font_px=opts.min_font_px,
    )
    d = plan.density
    margins = group_margins(plan.groups, d)
    group_vms = [
        _group_vm(pg, group_height(pg, d), m, fmt, color) for pg, m in zip(plan.groups, margins)
    ]
    today_vm = next(g for g in group_vms if g["relation"] == "today")

    footer = None
    if plan.hidden_count:
        footer = fmt.t(
            "hidden_footer",
            n=plan.hidden_count,
            date=fmt.short_date(today + dt.timedelta(days=opts.future_days)),
        )

    ctx = {
        "width": width,
        "height": height,
        "orientation": orientation,
        "frame": frame,
        "variant": variant.key,
        "color": color,
        "font_base": font_base.rstrip("/") + "/",
        "title": opts.title,
        "lang": fmt.language,
        "today": {
            "date": today,
            "day": today.day,
            "weekday": fmt.weekday(today),
            "month": fmt.month(today),
            "month_short": fmt.month_short(today),
            "year": today.year,
            "long": fmt.long_date(today),
            "week": fmt.t("week", n=today.isocalendar()[1]),
        },
        "d": d,
        "groups": group_vms,
        "today_group": today_vm,
        "has_upcoming": any(g["relation"] == "future" for g in group_vms),
        "strings": {
            "today": fmt.t("today"),
            "nothing_today": fmt.t("nothing_today"),
            "nothing_upcoming": fmt.t("nothing_upcoming"),
            "upcoming": fmt.t("upcoming"),
            "past": fmt.t("past"),
        },
        "footer": footer,
        "today_panel": (
            _today_panel(plan.today.group, variant, frame, orientation, opts.font_scale, fmt, color)
            if variant.today_panel
            else None
        ),
    }
    html = _env.get_template(variant.template).render(**ctx)
    return DisplayDocument(
        html=html, width=width, height=height, color_mode=color_mode, plan=plan, context=ctx
    )
