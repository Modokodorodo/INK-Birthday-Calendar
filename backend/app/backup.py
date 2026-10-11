"""Database snapshots and JSON export/import.

- Snapshots: consistent copies of the SQLite file (sqlite3 backup API) in
  `<data>/backups`, made daily, before every restore and on demand.
- Export/import: a portable JSON document with persons, events and settings.
"""

from __future__ import annotations

import datetime as dt
import logging
import re
import sqlite3
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .config import get_config
from .models import ApplicationSettings, Event, Person

log = logging.getLogger(__name__)
KEEP_SNAPSHOTS = 30
EXPORT_VERSION = 1
_NAME = re.compile(r"^ink-\d{8}-\d{6}(-[a-z0-9-]+)?\.db$")


def _db_path() -> Path | None:
    url = get_config().database_url
    return Path(url.removeprefix("sqlite:///")) if url.startswith("sqlite:///") else None


def snapshot(reason: str = "manual") -> Path | None:
    src = _db_path()
    if src is None or not src.exists():
        return None
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    reason = re.sub(r"[^a-z0-9-]", "", reason.lower())[:20] or "manual"
    dest = get_config().backup_dir / f"ink-{stamp}-{reason}.db"
    with sqlite3.connect(src) as source, sqlite3.connect(dest) as target:
        source.backup(target)
    prune()
    log.info("Database snapshot written: %s", dest.name)
    return dest


def list_snapshots() -> list[dict]:
    out = []
    for p in sorted(get_config().backup_dir.glob("ink-*.db"), reverse=True):
        st = p.stat()
        out.append(
            {
                "name": p.name,
                "size": st.st_size,
                "created_at": dt.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
            }
        )
    return out


def snapshot_path(name: str) -> Path | None:
    if not _NAME.match(name):
        return None
    p = get_config().backup_dir / name
    return p if p.is_file() else None


def prune(keep: int = KEEP_SNAPSHOTS) -> None:
    files = sorted(get_config().backup_dir.glob("ink-*.db"), reverse=True)
    for old in files[keep:]:
        old.unlink(missing_ok=True)


def daily_snapshot_if_needed() -> None:
    today = dt.datetime.now().strftime("%Y%m%d")
    if not any(p.name.startswith(f"ink-{today}") for p in get_config().backup_dir.glob("ink-*.db")):
        snapshot("daily")


# --------------------------------------------------------------------------
# JSON export / import

_PERSON_FIELDS = ("name", "date_of_birth", "birthday_month", "birthday_day", "category", "show_age", "notes")
_EVENT_FIELDS = (
    "title", "description", "event_type", "start_date", "end_date", "all_day", "start_time",
    "recurrence_rule", "show_anniversary_count", "category", "source", "external_id",
)
_SETTINGS_EXCLUDE = {"id"}


def _ser(v):
    return v.isoformat() if isinstance(v, (dt.date, dt.time)) else v


def export_data(db: Session) -> dict:
    persons = list(db.scalars(select(Person).order_by(Person.id)))
    events = list(db.scalars(select(Event).order_by(Event.id)))
    settings = db.get(ApplicationSettings, 1)
    return {
        "format": "ink-calendar",
        "version": EXPORT_VERSION,
        "exported_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "persons": [{"id": p.id, **{f: _ser(getattr(p, f)) for f in _PERSON_FIELDS}} for p in persons],
        "events": [
            {
                "id": e.id,
                "related_person_id": e.related_person_id,
                **{f: _ser(getattr(e, f)) for f in _EVENT_FIELDS},
            }
            for e in events
        ],
        "settings": (
            {c.name: getattr(settings, c.name) for c in settings.__table__.columns if c.name not in _SETTINGS_EXCLUDE}
            if settings
            else None
        ),
    }


def import_data(db: Session, data: dict) -> dict:
    """Replace all persons/events (and settings) with the export's content.

    Validates through the same schemas as the API before touching the
    database; a snapshot is taken first so a restore can always be undone.
    """
    from .schemas import EventIn, PersonIn, SettingsIn

    if data.get("format") != "ink-calendar":
        raise ValueError("Dit is geen INK Calendar-exportbestand")
    persons_in = []
    for raw in data.get("persons", []):
        dob = raw.get("date_of_birth")
        persons_in.append(
            (
                raw.get("id"),
                PersonIn(
                    name=raw["name"],
                    birthday_month=raw["birthday_month"],
                    birthday_day=raw["birthday_day"],
                    birth_year=int(dob[:4]) if dob else None,
                    category=raw.get("category"),
                    show_age=raw.get("show_age", True),
                    notes=raw.get("notes"),
                ),
            )
        )
    events_in = []
    for raw in data.get("events", []):
        fields = {k: raw.get(k) for k in EventIn.model_fields if k in raw and k != "related_person_id"}
        events_in.append((raw.get("related_person_id"), raw.get("source") or "manual", raw.get("external_id"), EventIn(**fields)))
    settings_in = SettingsIn(**data["settings"]) if data.get("settings") else None

    snapshot("pre-restore")
    db.execute(delete(Event))
    db.execute(delete(Person))
    id_map = {}
    for old_id, p in persons_in:
        person = Person(**p.to_model_fields())
        db.add(person)
        db.flush()
        id_map[old_id] = person.id
    for rel, source, ext, e in events_in:
        db.add(Event(**e.model_dump(exclude={"related_person_id"}), related_person_id=id_map.get(rel), source=source, external_id=ext))
    if settings_in:
        s = db.get(ApplicationSettings, 1) or ApplicationSettings(id=1)
        for k, v in settings_in.model_dump().items():
            setattr(s, k, v)
        db.merge(s)
    db.commit()
    return {"persons": len(persons_in), "events": len(events_in)}
