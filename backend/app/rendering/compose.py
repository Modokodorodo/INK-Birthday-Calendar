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
from ..calendar.planner import entry_height, group_height, group_margins
from .i18n import Formatter
from .profiles import effective_color_mode, get_profile
from .measure import text_width
from .variants import RowStyle, get_variant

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


def _entry_texts(entry, group_offset: int, fmt: Formatter) -> dict:
    """The strings shown for one entry (shared by measuring and rendering)."""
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
        "detail": detail,
        "span": span,
        "time": o.time.strftime("%H:%M") if o.time else None,
    }


_SIGN = {"past": -1, "today": 0, "future": 1}
SAFETY = 0.97  # measured widths are within ~2% of Chromium; keep a margin


def _title_fits(texts: dict, style: RowStyle, f: float, avail: float) -> bool:
    """Whether the title fits on one line next to its icon, time, span and detail."""
    row = style.title.size(f)
    used = 1.55 * row  # icon box: 1.1em + 0.45em margin
    if texts["time"]:
        time_style = style.time or style.title
        used += text_width(texts["time"], time_style, f) + 0.5 * time_style.size(f)
    if texts["span"]:
        used += text_width(texts["span"], style.span, f) + 0.6 * style.span.size(f)
    if texts["detail"]:
        used += text_width(texts["detail"], style.detail, f) + 0.7 * style.detail.size(f)
    return text_width(texts["title"], style.title, f) <= (avail - used) * SAFETY - 2


def _date_column_width(variant, groups, f: float, fmt: Formatter, today: dt.date) -> float:
    """Width of the date column: the widest label that may appear, plus a gap."""
    ls = variant.date_label
    widest = 0.0
    for g in groups:
        rel = fmt.relative(g.offset)
        if g.offset == 0:
            w = text_width(rel, ls.today, f)
        elif rel:
            w = text_width(rel, ls.relative, f)
        elif variant.key == "typographic":
            sub = fmt.weekday_short(g.date)
            if g.date.month != today.month:
                sub += " " + fmt.month_short(g.date)
            w = 1.35 * ls.number.size(f) + text_width(sub, ls.weekday, f)
        else:
            wd = max(text_width(fmt.weekday_short(g.date), ls.weekday, f), ls.weekday_min_em * ls.weekday.size(f))
            w = (
                wd
                + text_width(str(g.date.day), ls.number, f)
                + 0.55 * ls.number.size(f)  # spacing around the number
                + text_width(fmt.month_short(g.date), ls.month, f)
            )
        widest = max(widest, w)
    return float(round(widest + ls.gap_em * f))


def _entry_vm(entry, group_offset: int, fmt: Formatter, color: bool, h: int, wrap: bool) -> dict:
    o = entry.occ
    return {
        **_entry_texts(entry, group_offset, fmt),
        "type": o.event_type,
        "icon": icon_svg(o.event_type),
        "color": TYPE_COLORS.get(o.event_type, "black") if color else "black",
        "ongoing": entry.ongoing,
        "h": h,
        "wrap": wrap,
        "lh": round(h / 2, 1) if wrap else None,  # two lines share the row height
    }


def _group_vm(pg: PlannedGroup, d, lines_fn, height: int, margin: int, fmt: Formatter, color: bool) -> dict:
    g = pg.group
    rel_label = fmt.relative(g.offset)
    entries = []
    for e in pg.entries:
        h = entry_height(e, pg.relation, d, lines_fn)
        base = d.today_item_h if pg.relation == "today" else d.item_h
        entries.append(_entry_vm(e, g.offset, fmt, color, h, h > base))
    return {
        "date": g.date,
        "offset": g.offset,
        "relation": pg.relation,
        "day": g.date.day,
        "weekday": fmt.weekday_short(g.date),
        "weekday_long": fmt.weekday(g.date),
        "month": fmt.month_short(g.date),
        "month_long": fmt.month(g.date),
        "relative": rel_label,
        "entries": entries,
        "hidden": pg.hidden,
        "more": (fmt.t("more_today" if g.offset == 0 else "more", n=pg.hidden) if pg.hidden else None),
        "row_h": d.today_item_h if pg.relation == "today" else d.item_h,
        "height": height,
        "margin": margin,
    }


def _today_panel_rows(today_group, variant, orientation: str, scale: float, fmt: Formatter, min_font: float):
    """Heights of today's rows in variant C's panel (one or two lines each).

    The panel steps its text size down (never below the minimum readable
    size) until all of today's entries fit, so busy days stay complete.
    """
    spec = variant.today_panel[orientation]
    style = variant.today_row
    avail = variant.frames[orientation]["panel_w"] - 2 * spec["inset"]
    capacity = variant.frames[orientation]["rows_h"] + round(spec["grow_max"] * scale)
    best = None
    for step in (1.0, 0.88, 0.76, 0.66):
        font = spec["font"] * scale * step
        if best is not None and font < min_font:
            break
        row_h = round(spec["row_h"] * scale * step)
        wrap_h = round(spec["wrap_h"] * scale * step)
        rows = []
        for e in today_group.entries:
            fits = _title_fits(_entry_texts(e, 0, fmt), style, font, avail)
            rows.append((e, row_h if fits else row_h + wrap_h))
        best = (rows, row_h, font)
        if sum(h for _, h in rows) <= capacity:
            break
    return best


def _today_panel(rows, row_h: int, font: float, frame: dict, fmt: Formatter, color: bool):
    """Fit today's rows into the panel; an explicit "+N meer" row if needed."""
    budget = frame["rows_h"]
    shown, used = [], 0
    for e, h in rows:
        if used + h > budget:
            break
        shown.append((e, h))
        used += h
    hidden = len(rows) - len(shown)
    while hidden and shown and used + row_h > budget:  # make room for "+N meer"
        _, h = shown.pop()
        used -= h
        hidden += 1
    return {
        "entries": [_entry_vm(e, 0, fmt, color, h, h > row_h) for e, h in shown],
        "hidden": hidden,
        "more": fmt.t("more_today", n=hidden) if hidden else None,
        "row_h": row_h,
        "font": round(font, 1),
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
    today_group = next(g for g in groups if g.offset == 0)

    panel_rows = None
    today_need = 0
    if variant.today_panel:
        panel_rows, panel_row_h, panel_font = _today_panel_rows(
            today_group, variant, orientation, opts.font_scale, fmt, opts.min_font_px * opts.font_scale
        )
        today_need = sum(h for _, h in panel_rows)
    frame = variant.frame(orientation, today_need, opts.font_scale)
    column = variant.date_mode(orientation) == "column"

    date_w_cache: dict[float, float] = {}

    def date_w(d) -> float:
        if not column:
            return 0.0
        if d.font_px not in date_w_cache:
            date_w_cache[d.font_px] = _date_column_width(variant, groups, d.font_px, fmt, today)
        return date_w_cache[d.font_px]

    def lines_fn(entry, relation: str, d) -> int:
        style = variant.rows.get(relation)
        if style is None:
            return 1
        avail = variant.row_width(orientation, relation, frame, date_w(d))
        texts = _entry_texts(entry, _SIGN[relation], fmt)
        return 1 if _title_fits(texts, style, d.font_px, avail) else 2

    plan = plan_layout(
        groups,
        budget=frame["body_h"],
        densities=variant.densities(orientation, opts.font_scale),
        future_days=opts.future_days,
        max_future_days=horizon,
        adaptive=opts.adaptive,
        # "Tekstgrootte 130%" means: never smaller than 130% of the minimum.
        min_font_px=opts.min_font_px * opts.font_scale,
        lines_fn=lines_fn,
    )
    d = plan.density
    margins = group_margins(plan.groups, d)
    group_vms = [
        _group_vm(pg, d, lines_fn, group_height(pg, d, lines_fn), m, fmt, color)
        for pg, m in zip(plan.groups, margins)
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
        "date_mode": variant.date_mode(orientation),
        "date_w": date_w(d),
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
            _today_panel(panel_rows, panel_row_h, panel_font, frame, fmt, color) if panel_rows is not None else None
        ),
    }
    html = _env.get_template(variant.template).render(**ctx)
    return DisplayDocument(
        html=html, width=width, height=height, color_mode=color_mode, plan=plan, context=ctx
    )
