"""Layout variants: geometry + row metrics shared by the planner and templates.

Each variant exposes, per orientation:
- `frame`: fixed geometry (in CSS px) handed to the template,
- `body_h`: the height budget of the timeline area,
- `densities`: row metrics from spacious to most compact.

Templates must only use these numbers for anything that affects vertical
layout; that is what keeps the planner's calculation exact.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..calendar.planner import Density


def _d(name, font, item, today_item, gmin, tmin, gap, sgap, pad) -> Density:
    return Density(
        name=name,
        font_px=font,
        item_h=item,
        today_item_h=today_item,
        group_min_h=gmin,
        today_min_h=tmin,
        group_gap=gap,
        section_gap=sgap,
        today_pad=pad,
    )


@dataclass(frozen=True)
class Variant:
    key: str
    label: str
    description: str
    template: str
    frames: dict = field(default_factory=dict)  # orientation -> geometry dict
    density_sets: dict = field(default_factory=dict)  # orientation -> [Density]
    # Separate today panel (variant C): row height and panel space for today.
    today_panel: dict | None = None

    def frame(self, orientation: str, today_count: int = 0, scale: float = 1.0) -> dict:
        """Geometry for an orientation. A growable today panel takes extra rows
        from the list area when today has more entries than fit by default."""
        frame = dict(self.frames[orientation])
        if self.today_panel:
            spec = self.today_panel[orientation]
            row_h = int(round(spec["row_h"] * scale))
            fits = frame["rows_h"] // row_h
            extra = min(spec["grow_rows"], max(0, today_count - fits))
            if extra:
                grow = extra * row_h
                frame["rows_h"] += grow
                frame["panel_h"] += grow
                frame["body_y"] += grow
                frame["body_h"] -= grow
        return frame

    def densities(self, orientation: str, scale: float = 1.0) -> list[Density]:
        return [d.scaled(scale) for d in self.density_sets[orientation]]


_A_DENSITIES = [
    _d("spacious", 20, 32, 40, 32, 40, 10, 16, 10),
    _d("comfortable", 17, 27, 34, 27, 34, 7, 12, 8),
    _d("compact", 15, 22, 28, 22, 28, 4, 9, 6),
    _d("tight", 13, 18, 23, 18, 23, 2, 6, 4),
]

_B_DENSITIES = [
    _d("spacious", 20, 32, 42, 32, 42, 12, 14, 8),
    _d("comfortable", 17, 27, 34, 27, 34, 8, 10, 6),
    _d("compact", 15, 22, 28, 22, 28, 4, 8, 4),
    _d("tight", 13, 18, 23, 18, 23, 2, 6, 3),
]

# Variant C renders today in its own panel, so today takes no list height.
_C_DENSITIES = [
    _d("spacious", 21, 34, 0, 34, 0, 10, 14, 0),
    _d("comfortable", 18, 28, 0, 28, 0, 7, 10, 0),
    _d("compact", 15, 22, 0, 22, 0, 4, 8, 0),
    _d("tight", 13, 18, 0, 18, 0, 2, 6, 0),
]

VARIANTS: dict[str, Variant] = {
    v.key: v
    for v in [
        Variant(
            key="minimal",
            label="A · Minimal Editorial",
            description="Rustig en klassiek: een grote datum, een fijne lijn en een serif-lijst.",
            template="minimal.html.j2",
            frames={
                "landscape": dict(pad=28, side_w=236, rule_x=288, body_x=312, body_y=28, body_w=460, body_h=424),
                "portrait": dict(pad=28, header_h=184, rule_y=212, body_x=28, body_y=228, body_w=424, body_h=520),
            },
            density_sets={"landscape": _A_DENSITIES, "portrait": _A_DENSITIES},
        ),
        Variant(
            key="timeline",
            label="B · Modern Timeline",
            description="Een verticale tijdlijn met knooppunten; vandaag als contrastbalk.",
            template="timeline.html.j2",
            frames={
                "landscape": dict(pad=24, header_h=72, body_x=24, body_y=114, body_w=752, body_h=322, date_w=112),
                "portrait": dict(pad=24, header_h=104, body_x=24, body_y=146, body_w=432, body_h=610, date_w=96),
            },
            density_sets={"landscape": _B_DENSITIES, "portrait": _B_DENSITIES},
        ),
        Variant(
            key="typographic",
            label="C · Contemporary Typography",
            description="Uitgesproken typografie: vandaag als zwart vlak, grote cijfers.",
            template="typographic.html.j2",
            frames={
                "landscape": dict(panel_w=340, panel_h=480, body_x=368, body_y=28, body_w=404, body_h=404, rows_h=196),
                "portrait": dict(panel_w=480, panel_h=330, body_x=28, body_y=358, body_w=424, body_h=394, rows_h=118),
            },
            density_sets={"landscape": _C_DENSITIES, "portrait": _C_DENSITIES},
            # grow_rows: extra today rows the panel may grow by (taken from the list).
            today_panel={
                "landscape": dict(row_h=38, font=24, grow_rows=0),
                "portrait": dict(row_h=36, font=22, grow_rows=4),
            },
        ),
    ]
}

DEFAULT_VARIANT = "minimal"


def get_variant(key: str | None) -> Variant:
    return VARIANTS.get(key or DEFAULT_VARIANT, VARIANTS[DEFAULT_VARIANT])
