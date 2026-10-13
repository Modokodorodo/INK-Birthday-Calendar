"""Layout variants: geometry, row metrics and text styles.

Shared by the planner (heights), the measuring step (widths, line wrapping)
and the templates. Templates must use exactly these numbers for anything that
affects layout; that is what keeps the plan exact.

Two date layouts exist:
- "column" (landscape): the date sits in a column left of the rows. Its width
  is measured from the actual labels, never wider than needed.
- "header" (portrait): the date is a small header above each day, so titles
  get the full width of the narrow screen.

Long titles wrap to a second line when they do not fit (measured with the real
fonts); only text that still does not fit is ellipsized.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from ..calendar.planner import Density
from .measure import TextStyle


def _density(
    name: str,
    f: float,
    item: int,
    *,
    today_scale: float,
    gap: int,
    section: int,
    pad: int,
    header: bool,
    separate_today: bool = False,
) -> Density:
    """Row metrics derived from the body font size `f` and row height `item`."""
    today_item = round(item * 1.25)
    if separate_today:  # today lives in its own panel (variant C)
        today_item, pad = 0, 0
    return Density(
        name=name,
        font_px=f,
        item_h=item,
        today_item_h=today_item,
        group_min_h=item,
        today_min_h=today_item,
        group_gap=gap,
        section_gap=section,
        today_pad=pad,
        header_h=round(f * 1.5) if header else 0,
        today_header_h=round(f * 1.6) if header and not separate_today else 0,
        wrap_h=round(f * 1.22),
        today_wrap_h=0 if separate_today else round(f * today_scale * 1.18),
    )


@dataclass(frozen=True)
class RowStyle:
    """Fonts of one kind of row (past, today or upcoming)."""

    title: TextStyle  # also the row's own font (the icon box uses it)
    detail: TextStyle  # age / anniversary count ("wordt 34")
    span: TextStyle  # date range of multi-day events ("23–25 okt")
    time: TextStyle | None = None  # start time; defaults to the title font


@dataclass(frozen=True)
class DateLabelStyle:
    """Fonts of the date column, used to measure its width."""

    weekday: TextStyle
    weekday_min_em: float  # fixed width of the weekday so numbers line up
    number: TextStyle
    month: TextStyle
    relative: TextStyle  # "Morgen", "Gisteren"
    today: TextStyle  # "Vandaag"
    gap_em: float  # space between column and rows, in body font units


@dataclass(frozen=True)
class Variant:
    key: str
    label: str
    description: str
    template: str
    frames: dict = field(default_factory=dict)  # orientation -> geometry dict
    density_sets: dict = field(default_factory=dict)  # orientation -> [Density]
    rows: dict = field(default_factory=dict)  # relation -> RowStyle
    date_label: DateLabelStyle | None = None
    # (orientation, relation, frame, date_w) -> width available to a whole row
    row_width: Callable[[str, str, dict, float], float] | None = None
    # Separate today panel (variant C).
    today_panel: dict | None = None
    today_row: RowStyle | None = None

    def date_mode(self, orientation: str) -> str:
        return self.frames[orientation]["date_mode"]

    def frame(self, orientation: str, today_need_h: int = 0, scale: float = 1.0) -> dict:
        """Geometry for an orientation. A growable today panel takes extra
        height from the list area when today needs more than fits by default."""
        frame = dict(self.frames[orientation])
        if self.today_panel:
            spec = self.today_panel[orientation]
            extra = min(round(spec["grow_max"] * scale), max(0, today_need_h - frame["rows_h"]))
            if extra:
                frame["rows_h"] += extra
                frame["panel_h"] += extra
                frame["body_y"] += extra
                frame["body_h"] -= extra
        return frame

    def densities(self, orientation: str, scale: float = 1.0) -> list[Density]:
        return [d.scaled(scale) for d in self.density_sets[orientation]]


_DEFAULT_SPECS = [  # name, body font, row height, group gap, section gap, today padding
    ("spacious", 20, 32, 10, 16, 10),
    ("comfortable", 17, 27, 7, 12, 8),
    ("compact", 15, 22, 4, 9, 6),
    ("tight", 13, 18, 2, 6, 4),
]
_C_SPECS = [
    ("spacious", 21, 34, 10, 14, 0),
    ("comfortable", 18, 28, 7, 10, 0),
    ("compact", 15, 22, 4, 8, 0),
    ("tight", 13, 18, 2, 6, 0),
]


def _set(header: bool, today_scale: float, separate_today: bool = False, specs=_DEFAULT_SPECS) -> list[Density]:
    return [
        _density(n, f, item, today_scale=today_scale, gap=gap, section=sec, pad=pad, header=header,
                 separate_today=separate_today)
        for n, f, item, gap, sec, pad in specs
    ]


T = TextStyle

# ---------------------------------------------------------------- A · Minimal
A_TODAY_INSET = 19  # 5px accent bar + 14px padding
_A_ROWS = {
    "past": RowStyle(T("fraunces-italic", 400, 0.9), T("inter", 500, 0.9 * 0.78), T("inter", 500, 0.9 * 0.78)),
    "future": RowStyle(T("inter", 500, 1.0), T("inter", 500, 0.78), T("inter", 500, 0.78)),
    "today": RowStyle(T("fraunces", 600, 1.28), T("inter", 600, 1.28 * 0.66), T("inter", 500, 1.28 * 0.78)),
}


def _a_row_width(orientation: str, relation: str, frame: dict, date_w: float) -> float:
    return frame["body_w"] - date_w - (A_TODAY_INSET if relation == "today" else 0)


# --------------------------------------------------------------- B · Timeline
B_AXIS_W = 30  # axis column (node + line)
B_ROW_INDENT = 6
B_BAND_PAD_R = 14
_B_ROWS = {
    "past": RowStyle(T("inter", 400, 0.88), T("inter", 400, 0.88 * 0.78), T("inter", 400, 0.88 * 0.78)),
    "future": RowStyle(T("inter", 500, 1.0), T("inter", 500, 0.78), T("inter", 500, 0.78)),
    "today": RowStyle(T("grotesk", 700, 1.22), T("inter", 600, 1.22 * 0.7), T("grotesk", 700, 1.22 * 0.78)),
}


def _b_row_width(orientation: str, relation: str, frame: dict, date_w: float) -> float:
    pad_r = B_BAND_PAD_R if relation == "today" else 0
    return frame["body_w"] - date_w - B_AXIS_W - B_ROW_INDENT - pad_r


# ------------------------------------------------------------ C · Typography
_C_ROWS = {
    "past": RowStyle(T("inter", 400, 0.88), T("inter", 400, 0.88 * 0.78), T("inter", 400, 0.88 * 0.78)),
    "future": RowStyle(T("inter", 500, 1.0), T("inter", 500, 0.78), T("inter", 500, 0.78)),
}


def _c_row_width(orientation: str, relation: str, frame: dict, date_w: float) -> float:
    return frame["body_w"] - date_w


VARIANTS: dict[str, Variant] = {
    v.key: v
    for v in [
        Variant(
            key="minimal",
            label="A · Minimal Editorial",
            description="Rustig en klassiek: een grote datum, een fijne lijn en een serif-lijst.",
            template="minimal.html.j2",
            frames={
                "landscape": dict(date_mode="column", pad=28, side_w=192, big=156, rule_x=240,
                                  body_x=262, body_y=28, body_w=510, body_h=424),
                "portrait": dict(date_mode="header", pad=28, header_h=176, rule_y=204,
                                 body_x=28, body_y=222, body_w=424, body_h=528),
            },
            density_sets={"landscape": _set(False, 1.28), "portrait": _set(True, 1.28)},
            rows=_A_ROWS,
            date_label=DateLabelStyle(
                weekday=T("inter", 500, 0.8), weekday_min_em=1.6,
                number=T("fraunces", 600, 1.04), month=T("inter", 500, 0.8),
                relative=T("fraunces-italic", 500, 0.92), today=T("fraunces", 700, 0.92),
                gap_em=0.8,
            ),
            row_width=_a_row_width,
        ),
        Variant(
            key="timeline",
            label="B · Modern Timeline",
            description="Een verticale tijdlijn met knooppunten; vandaag als contrastbalk.",
            template="timeline.html.j2",
            frames={
                "landscape": dict(date_mode="column", pad=24, header_h=72, body_x=24, body_y=114,
                                  body_w=752, body_h=322),
                "portrait": dict(date_mode="header", pad=24, header_h=104, body_x=24, body_y=146,
                                 body_w=432, body_h=610),
            },
            density_sets={"landscape": _set(False, 1.22), "portrait": _set(True, 1.22)},
            rows=_B_ROWS,
            date_label=DateLabelStyle(
                weekday=T("grotesk", 500, 0.9), weekday_min_em=0,
                number=T("grotesk", 700, 0.9), month=T("grotesk", 500, 0.9),
                relative=T("grotesk", 700, 0.9), today=T("grotesk", 700, 0.95),
                gap_em=0.5,
            ),
            row_width=_b_row_width,
        ),
        Variant(
            key="typographic",
            label="C · Contemporary Typography",
            description="Uitgesproken typografie: vandaag als zwart vlak, grote cijfers.",
            template="typographic.html.j2",
            frames={
                "landscape": dict(date_mode="column", panel_w=296, panel_h=480, body_x=322, body_y=28,
                                  body_w=450, body_h=404, rows_h=196),
                "portrait": dict(date_mode="header", panel_w=480, panel_h=330, body_x=28, body_y=358,
                                 body_w=424, body_h=394, rows_h=118),
            },
            density_sets={
                "landscape": _set(False, 1.0, separate_today=True, specs=_C_SPECS),
                "portrait": _set(True, 1.0, separate_today=True, specs=_C_SPECS),
            },
            rows=_C_ROWS,
            date_label=DateLabelStyle(
                weekday=T("inter", 600, 0.74), weekday_min_em=0,
                number=T("grotesk", 700, 1.45), month=T("inter", 600, 0.74),
                relative=T("grotesk", 700, 0.74, letter_spacing=0.06, uppercase=True),
                today=T("grotesk", 700, 0.74),
                gap_em=0.7,
            ),
            row_width=_c_row_width,
            # Today's panel, in px at font scale 1: row height, font size, extra
            # height of a two-line row, side inset, and how much the portrait
            # panel may grow at the list's expense.
            today_panel={
                "landscape": dict(row_h=38, font=24, wrap_h=29, inset=28, grow_max=0),
                "portrait": dict(row_h=36, font=22, wrap_h=27, inset=28, grow_max=150),
            },
            today_row=RowStyle(T("inter", 600, 1.0), T("inter", 600, 0.66), T("inter", 500, 0.78),
                               time=T("inter", 600, 0.66)),
        ),
    ]
}

DEFAULT_VARIANT = "minimal"


def get_variant(key: str | None) -> Variant:
    return VARIANTS.get(key or DEFAULT_VARIANT, VARIANTS[DEFAULT_VARIANT])
