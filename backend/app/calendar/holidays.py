"""Built-in public holiday providers (computed, never stored).

Regions: "BE" (Belgium), "NL" (the Netherlands) or "none".
"""

from __future__ import annotations

import datetime as dt

from .dates import easter_sunday

HOLIDAY_REGIONS = {"none": "Geen", "BE": "België", "NL": "Nederland"}


def _be(year: int) -> list[tuple[dt.date, str]]:
    easter = easter_sunday(year)
    d = dt.timedelta
    return [
        (dt.date(year, 1, 1), "Nieuwjaar"),
        (easter, "Pasen"),
        (easter + d(days=1), "Paasmaandag"),
        (dt.date(year, 5, 1), "Dag van de Arbeid"),
        (easter + d(days=39), "O.L.H. Hemelvaart"),
        (easter + d(days=49), "Pinksteren"),
        (easter + d(days=50), "Pinkstermaandag"),
        (dt.date(year, 7, 21), "Nationale feestdag"),
        (dt.date(year, 8, 15), "O.L.V. Hemelvaart"),
        (dt.date(year, 11, 1), "Allerheiligen"),
        (dt.date(year, 11, 11), "Wapenstilstand"),
        (dt.date(year, 12, 6), "Sinterklaas"),
        (dt.date(year, 12, 25), "Kerstmis"),
        (dt.date(year, 12, 31), "Oudejaarsavond"),
    ]


def _nl(year: int) -> list[tuple[dt.date, str]]:
    easter = easter_sunday(year)
    d = dt.timedelta
    kingsday = dt.date(year, 4, 27)
    if kingsday.weekday() == 6:  # moved to Saturday when on a Sunday
        kingsday = dt.date(year, 4, 26)
    return [
        (dt.date(year, 1, 1), "Nieuwjaarsdag"),
        (easter - d(days=2), "Goede Vrijdag"),
        (easter, "Eerste Paasdag"),
        (easter + d(days=1), "Tweede Paasdag"),
        (kingsday, "Koningsdag"),
        (dt.date(year, 5, 5), "Bevrijdingsdag"),
        (easter + d(days=39), "Hemelvaartsdag"),
        (easter + d(days=49), "Eerste Pinksterdag"),
        (easter + d(days=50), "Tweede Pinksterdag"),
        (dt.date(year, 12, 5), "Pakjesavond"),
        (dt.date(year, 12, 25), "Eerste Kerstdag"),
        (dt.date(year, 12, 26), "Tweede Kerstdag"),
        (dt.date(year, 12, 31), "Oudejaarsavond"),
    ]


_PROVIDERS = {"BE": _be, "NL": _nl}


def holidays_between(region: str, start: dt.date, end: dt.date) -> list[tuple[dt.date, str]]:
    provider = _PROVIDERS.get(region)
    if provider is None:
        return []
    out: list[tuple[dt.date, str]] = []
    for year in range(start.year, end.year + 1):
        out.extend((day, name) for day, name in provider(year) if start <= day <= end)
    return sorted(out)
