"""Person CRUD."""

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..calendar import annual_date
from ..db import get_db
from ..models import Person
from ..schemas import PersonIn, PersonOut
from ..services import get_settings, today_local

router = APIRouter(prefix="/api/persons", tags=["persons"], dependencies=[Depends(require_admin)])


def person_out(p: Person, today: dt.date, leap_rule: str) -> PersonOut:
    out = PersonOut.model_validate(p)
    nxt = annual_date(p.birthday_month, p.birthday_day, today.year, leap_rule)
    if nxt < today:
        nxt = annual_date(p.birthday_month, p.birthday_day, today.year + 1, leap_rule)
    out.next_birthday = nxt
    out.days_until = (nxt - today).days
    out.turns = nxt.year - p.birth_year if p.birth_year else None
    return out


@router.get("", response_model=list[PersonOut])
def list_persons(
    q: str | None = Query(default=None, max_length=100),
    sort: str = Query(default="upcoming", pattern="^(upcoming|name)$"),
    db: Session = Depends(get_db),
):
    settings = get_settings(db)
    today = today_local(settings)
    stmt = select(Person)
    if q:
        stmt = stmt.where(Person.name.ilike(f"%{q.strip()}%"))
    people = [person_out(p, today, settings.leap_day_rule) for p in db.scalars(stmt)]
    if sort == "name":
        people.sort(key=lambda p: p.name.lower())
    else:
        people.sort(key=lambda p: (p.days_until, p.name.lower()))
    return people


def _get(db: Session, person_id: int) -> Person:
    p = db.get(Person, person_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Persoon niet gevonden")
    return p


@router.get("/{person_id}", response_model=PersonOut)
def get_person(person_id: int, db: Session = Depends(get_db)):
    settings = get_settings(db)
    return person_out(_get(db, person_id), today_local(settings), settings.leap_day_rule)


@router.post("", response_model=PersonOut, status_code=status.HTTP_201_CREATED)
def create_person(body: PersonIn, db: Session = Depends(get_db)):
    p = Person(**body.to_model_fields())
    db.add(p)
    db.commit()
    settings = get_settings(db)
    return person_out(p, today_local(settings), settings.leap_day_rule)


@router.put("/{person_id}", response_model=PersonOut)
def update_person(person_id: int, body: PersonIn, db: Session = Depends(get_db)):
    p = _get(db, person_id)
    for k, v in body.to_model_fields().items():
        setattr(p, k, v)
    db.commit()
    settings = get_settings(db)
    return person_out(p, today_local(settings), settings.leap_day_rule)


@router.delete("/{person_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_person(person_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, person_id))
    db.commit()
