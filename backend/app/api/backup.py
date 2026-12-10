"""Backup, restore and sample data endpoints."""

import datetime as dt
import json

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from .. import backup
from ..auth import require_admin
from ..db import get_db
from ..sample_data import load_sample_data, remove_sample_data

router = APIRouter(prefix="/api/backup", tags=["backup"], dependencies=[Depends(require_admin)])


@router.get("/export")
def export(db: Session = Depends(get_db)):
    name = f"ink-calendar-{dt.date.today().isoformat()}.json"
    return JSONResponse(
        backup.export_data(db),
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.post("/import")
async def import_(file: UploadFile = File(...), db: Session = Depends(get_db)):
    raw = await file.read(10 * 1024 * 1024 + 1)
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "Bestand is te groot")
    try:
        data = json.loads(raw)
        return backup.import_data(db, data)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Het bestand is geen geldige JSON") from None
    except (ValueError, KeyError, TypeError, ValidationError) as exc:
        db.rollback()
        msg = str(exc) if isinstance(exc, ValueError) and not isinstance(exc, ValidationError) else "Het bestand bevat ongeldige gegevens"
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, msg) from None


@router.get("/snapshots")
def snapshots():
    return backup.list_snapshots()


@router.post("/snapshots", status_code=status.HTTP_201_CREATED)
def create_snapshot():
    path = backup.snapshot("manual")
    if path is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Snapshots zijn alleen mogelijk met SQLite")
    return {"name": path.name}


@router.get("/snapshots/{name}")
def download_snapshot(name: str):
    path = backup.snapshot_path(name)
    if path is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Snapshot niet gevonden")
    return FileResponse(path, filename=name, media_type="application/vnd.sqlite3")


@router.post("/sample-data")
def sample_data(db: Session = Depends(get_db)):
    backup.snapshot("pre-sample")
    return {"added": load_sample_data(db)}


@router.delete("/sample-data")
def delete_sample_data(db: Session = Depends(get_db)):
    backup.snapshot("pre-sample-removal")
    return {"removed": remove_sample_data(db)}
