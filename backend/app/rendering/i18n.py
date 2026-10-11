"""Display strings and date formatting (locale-independent, no OS locales)."""

from __future__ import annotations

import datetime as dt

STRINGS = {
    "nl": {
        "months": [
            "januari", "februari", "maart", "april", "mei", "juni", "juli",
            "augustus", "september", "oktober", "november", "december",
        ],
        "months_short": ["jan", "feb", "mrt", "apr", "mei", "jun", "jul", "aug", "sep", "okt", "nov", "dec"],
        "weekdays": ["maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag"],
        "weekdays_short": ["ma", "di", "wo", "do", "vr", "za", "zo"],
        "today": "Vandaag",
        "tomorrow": "Morgen",
        "yesterday": "Gisteren",
        "past": "Voorbij",
        "upcoming": "Binnenkort",
        "nothing_today": "Niets gepland vandaag",
        "nothing_upcoming": "Geen gebeurtenissen in de komende weken",
        "more": "+{n} meer",
        "more_today": "+{n} meer vandaag",
        "hidden_footer": "+{n} meer tot {date}",
        "in_days": "over {n} dagen",
        "until": "t/m {date}",
        "day_of": "dag {i} van {n}",
        "age_future": "wordt {n}",
        "age_today": "{n} jaar",
        "age_past": "werd {n}",
        "years": "{n} jaar",
        "week": "week {n}",
        "updated": "bijgewerkt {date}",
    },
    "en": {
        "months": [
            "January", "February", "March", "April", "May", "June", "July",
            "August", "September", "October", "November", "December",
        ],
        "months_short": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
        "weekdays": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
        "weekdays_short": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "today": "Today",
        "tomorrow": "Tomorrow",
        "yesterday": "Yesterday",
        "past": "Recently",
        "upcoming": "Coming up",
        "nothing_today": "Nothing planned today",
        "nothing_upcoming": "Nothing in the coming weeks",
        "more": "+{n} more",
        "more_today": "+{n} more today",
        "hidden_footer": "+{n} more until {date}",
        "in_days": "in {n} days",
        "until": "until {date}",
        "day_of": "day {i} of {n}",
        "age_future": "turns {n}",
        "age_today": "{n} today",
        "age_past": "turned {n}",
        "years": "{n} years",
        "week": "week {n}",
        "updated": "updated {date}",
    },
}

LANGUAGES = {"nl": "Nederlands", "en": "English"}


class Formatter:
    def __init__(self, language: str = "nl"):
        self.s = STRINGS.get(language, STRINGS["nl"])
        self.language = language if language in STRINGS else "nl"

    def t(self, key: str, **kw) -> str:
        return self.s[key].format(**kw)

    def month(self, d: dt.date) -> str:
        return self.s["months"][d.month - 1]

    def month_short(self, d: dt.date) -> str:
        return self.s["months_short"][d.month - 1]

    def weekday(self, d: dt.date) -> str:
        return self.s["weekdays"][d.weekday()]

    def weekday_short(self, d: dt.date) -> str:
        return self.s["weekdays_short"][d.weekday()]

    def short_date(self, d: dt.date) -> str:
        """'14 okt' / 'Oct 14'."""
        if self.language == "en":
            return f"{self.month_short(d)} {d.day}"
        return f"{d.day} {self.month_short(d)}"

    def long_date(self, d: dt.date) -> str:
        """'zaterdag 10 oktober 2026'."""
        if self.language == "en":
            return f"{self.weekday(d)}, {self.month(d)} {d.day}, {d.year}"
        return f"{self.weekday(d)} {d.day} {self.month(d)} {d.year}"

    def relative(self, offset: int) -> str | None:
        return {0: self.s["today"], 1: self.s["tomorrow"], -1: self.s["yesterday"]}.get(offset)

    def range(self, start: dt.date, end: dt.date) -> str:
        """'12–19 okt' or '28 okt – 3 nov'."""
        if start.month == end.month and start.year == end.year:
            if self.language == "en":
                return f"{self.month_short(start)} {start.day}–{end.day}"
            return f"{start.day}–{end.day} {self.month_short(end)}"
        return f"{self.short_date(start)} – {self.short_date(end)}"
