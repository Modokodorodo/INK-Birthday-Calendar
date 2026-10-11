"""Calendar events CRUD plus computed occurrences and overview."""

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..calendar import EngineOptions, collect_occurrences
from ..db import get_db
from ..models import Event, Person
from ..schemas import EventIn, EventOut, OccurrenceOut
from ..services import get_settings, load_records, today_local

router = APIRouter(prefix="/api/calendar", tags=["calendar"], dependencies=[Depends(require_admin)])


# --------------------------------------------------------------------------
# Events


@router.get("/events", response_model=list[EventOut])
def list_events(
    q: str | None = Query(default=None, max_length=100),
    event_type: str | None = Query(default=None, alias="type"),
    db: Session = Depends(get_db),
):
    stmt = select(Event).order_by(Event.start_date)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Event.title.ilike(like), Event.description.ilike(like)))
    if event_type:
        stmt = stmt.where(Event.event_type == event_type)
    return list(db.scalars(stmt))


def _get(db: Session, event_id: int) -> Event:
    ev = db.get(Event, event_id)
    if ev is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Gebeurtenis niet gevonden")
    return ev


def _check_person(db: Session, body: EventIn) -> None:
    if body.related_person_id is not None and db.get(Person, body.related_person_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Gekoppelde persoon bestaat niet")


@router.get("/events/{event_id}", response_model=EventOut)
def get_event(event_id: int, db: Session = Depends(get_db)):
    return _get(db, event_id)


@router.post("/events", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(body: EventIn, db: Session = Depends(get_db)):
    _check_person(db, body)
    ev = Event(**body.model_dump(), source="manual")
    db.add(ev)
    db.commit()
    return ev


@router.put("/events/{event_id}", response_model=EventOut)
def update_event(event_id: int, body: EventIn, db: Session = Depends(get_db)):
    ev = _get(db, event_id)
    _check_person(db, body)
    for k, v in body.model_dump().items():
        setattr(ev, k, v)
    db.commit()
    return ev


@router.delete("/events/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(event_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, event_id))
    db.commit()


# --------------------------------------------------------------------------
# Computed views


def _occurrences(db: Session, start: dt.date, end: dt.date, today: dt.date) -> list[OccurrenceOut]:
    settings = get_settings(db)
    persons, events = load_records(db)
    occ = collect_occurrences(
        persons,
        events,
        start,
        end,
        EngineOptions(
            leap_day_rule=settings.leap_day_rule,
            show_ages=settings.show_ages,
            holiday_region=settings.holiday_region,
        ),
    )
    return [
        OccurrenceOut(
            key=o.key,
            date=o.date,
            end_date=o.end_date,
            title=o.title,
            event_type=o.event_type,
            years=o.years,
            time=o.time,
            person_id=o.person_id,
            event_id=o.event_id,
            category=o.category,
            source=o.source,
            days_until=(o.date - today).days,
        )
        for o in occ
    ]


@router.get("/occurrences", response_model=list[OccurrenceOut])
def occurrences(start: dt.date, end: dt.date, db: Session = Depends(get_db)):
    if end < start:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Einde ligt vóór het begin")
    if (end - start).days > 400:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Periode is te lang (max. 400 dagen)")
    return _occurrences(db, start, end, today_local(get_settings(db)))


@router.get("/overview")
def overview(date: dt.date | None = None, db: Session = Depends(get_db)):
    """Data for the dashboard: today, birthdays, holidays and important dates."""
    settings = get_settings(db)
    today = date or today_local(settings)
    occ = _occurrences(db, today, today + dt.timedelta(days=120), today)
    ongoing = [o for o in occ if o.date < today <= o.end_date]
    todays = [o for o in occ if o.date == today] + ongoing
    upcoming = [o for o in occ if o.date > today]
    return {
        "today": today,
        "today_events": todays,
        "birthdays": [o for o in upcoming if o.event_type == "birthday"][:8],
        "holidays": [o for o in upcoming if o.event_type == "holiday"][:4],
        "important": [
            o
            for o in upcoming
            if o.event_type not in ("birthday", "holiday") and o.days_until <= 60
        ][:8],
        "counts": {
            "persons": db.query(Person).count(),
            "events": db.query(Event).count(),
            "next_30_days": sum(1 for o in upcoming if o.days_until <= 30),
        },
    }
