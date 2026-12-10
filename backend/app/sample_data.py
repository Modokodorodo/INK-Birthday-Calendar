"""Fictional sample data for development, demos and tests.

Includes edge cases on purpose: a February 29 birthday, persons without a
birth year, a busy day (21 March), multi-day vacations, timed events and
several recurrence patterns.
"""

from __future__ import annotations

import datetime as dt

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .models import Event, Person

D = dt.date

# (name, month, day, birth year or None, category)
PERSONS = [
    ("Thomas Willems", 1, 8, 1985, "Vrienden"),
    ("Sarah Goossens", 1, 23, 1993, "Collega's"),
    ("Jonas Wouters", 2, 14, 1990, "Vrienden"),
    ("Femke Hermans", 2, 29, 1996, "Familie"),
    ("Opa Jef", 3, 3, 1944, "Familie"),
    ("Emma Janssens", 3, 21, 1991, "Vrienden"),
    ("Lucas Peeters", 3, 21, 1987, "Collega's"),
    ("Noor Maes", 3, 21, None, "Vrienden"),
    ("Elise Claes", 3, 21, 1960, "Buren"),
    ("Vic De Smet", 3, 21, 2019, "Familie"),
    ("Oma Marleen", 3, 22, 1948, "Familie"),
    ("Lotte Dubois", 4, 9, None, "Vrienden"),
    ("Bram Jacobs", 4, 27, 2015, "Familie"),
    ("Ines Lambrechts", 5, 12, 1989, "Collega's"),
    ("Mila Van den Broeck", 5, 30, 2021, "Familie"),
    ("Pieter Mertens", 6, 17, 1979, "Vrienden"),
    ("Hanne Coppens", 7, 4, None, "Collega's"),
    ("Arthur Desmet", 7, 19, 2012, "Familie"),
    ("Julie Verstraete", 8, 2, 1994, "Vrienden"),
    ("Ruben Smets", 8, 25, 1982, "Buren"),
    ("Fien Aerts", 9, 9, 1999, "Familie"),
    ("Wout Michiels", 9, 28, 1975, "Collega's"),
    ("Charlotte Bogaerts", 10, 7, 1986, "Vrienden"),
    ("Kobe Martens", 10, 12, 2010, "Familie"),
    ("Tante Rita", 10, 15, 1956, "Familie"),
    ("Nina Vandenberghe", 10, 15, 1992, "Vrienden"),
    ("Stijn Hendrickx", 10, 24, 1984, "Collega's"),
    ("Lien Segers", 11, 3, None, "Buren"),
    ("Mathis De Backer", 11, 18, 2017, "Familie"),
    ("Anke Leclercq", 12, 1, 1988, "Vrienden"),
    ("Daan Wuyts", 12, 12, 1991, "Collega's"),
    ("Oma Paula", 12, 24, 1946, "Familie"),
    ("Jasper Lemmens", 12, 30, 2005, "Familie"),
]

EVENTS = [
    dict(title="Trouwdag Tom & Sofie", event_type="anniversary", start_date=D(2014, 6, 14),
         recurrence_rule="FREQ=YEARLY", show_anniversary_count=True),
    dict(title="Samen sinds", event_type="anniversary", start_date=D(2009, 10, 30),
         recurrence_rule="FREQ=YEARLY", show_anniversary_count=True),
    dict(title="Sleutel van ons huis", event_type="anniversary", start_date=D(2018, 10, 5),
         recurrence_rule="FREQ=YEARLY", show_anniversary_count=True),
    dict(title="Bobby wordt een jaartje ouder", event_type="custom", start_date=D(2018, 5, 3),
         recurrence_rule="FREQ=YEARLY", show_anniversary_count=True),
    dict(title="Moederdag", event_type="custom", start_date=D(2020, 5, 10),
         recurrence_rule="FREQ=YEARLY;BYMONTH=5;BYDAY=2SU"),
    dict(title="Vaderdag", event_type="custom", start_date=D(2020, 6, 14),
         recurrence_rule="FREQ=YEARLY;BYMONTH=6;BYDAY=2SU"),
    dict(title="Wintertijd: klok 1 uur terug", event_type="reminder", start_date=D(2020, 10, 25),
         recurrence_rule="FREQ=YEARLY;BYMONTH=10;BYDAY=-1SU"),
    dict(title="Papiercontainer buiten", event_type="reminder", start_date=D(2025, 1, 7),
         recurrence_rule="FREQ=MONTHLY;BYDAY=1TU"),
    dict(title="Zwemles Vic", event_type="event", start_date=D(2026, 9, 2), all_day=False,
         start_time=dt.time(16, 30), recurrence_rule="FREQ=WEEKLY;UNTIL=20261216"),
    dict(title="Tandarts", event_type="event", start_date=D(2026, 10, 13), all_day=False,
         start_time=dt.time(14, 30)),
    dict(title="Etentje bij Wouter & An", event_type="event", start_date=D(2026, 10, 17),
         all_day=False, start_time=dt.time(19, 0)),
    dict(title="Weekendje Ardennen", event_type="vacation", start_date=D(2026, 10, 23),
         end_date=D(2026, 10, 25)),
    dict(title="Herfstvakantie", event_type="vacation", start_date=D(2026, 10, 31),
         end_date=D(2026, 11, 8)),
    dict(title="Kerstdiner bij oma", event_type="event", start_date=D(2026, 12, 25),
         all_day=False, start_time=dt.time(18, 0)),
    dict(title="Skivakantie Oostenrijk", event_type="vacation", start_date=D(2027, 2, 13),
         end_date=D(2027, 2, 20)),
    dict(title="Zomer in Bretagne", event_type="vacation", start_date=D(2027, 7, 10),
         end_date=D(2027, 7, 24)),
]


def make_person(name, month, day, year, category) -> Person:
    return Person(
        name=name,
        birthday_month=month,
        birthday_day=day,
        date_of_birth=D(year, month, day) if year else None,
        category=category,
        show_age=True,
    )


def load_sample_data(db: Session) -> int:
    """Insert sample persons/events. Returns the number of rows added."""
    persons = [make_person(*p) for p in PERSONS]
    db.add_all(persons)
    db.flush()
    by_name = {p.name: p for p in persons}
    events = []
    for spec in EVENTS:
        spec = dict(spec)
        spec.setdefault("all_day", True)
        ev = Event(source="sample", **spec)
        if ev.title == "Zwemles Vic":
            ev.related_person_id = by_name["Vic De Smet"].id
        events.append(ev)
    db.add_all(events)
    db.commit()
    return len(persons) + len(events)


def remove_sample_data(db: Session) -> int:
    """Delete the sample persons and events. Returns the number of rows removed.

    Sample events carry source="sample". Persons have no marker, so they are
    matched on name and full birthday (including the birth year), which a real
    person practically never shares with the fictional set.
    """
    removed = db.execute(delete(Event).where(Event.source == "sample")).rowcount or 0
    wanted = {(n, m, d, D(y, m, d) if y else None) for n, m, d, y, _ in PERSONS}
    for person in db.scalars(select(Person)):
        key = (person.name, person.birthday_month, person.birthday_day, person.date_of_birth)
        if key in wanted:
            db.delete(person)
            removed += 1
    db.commit()
    return removed
