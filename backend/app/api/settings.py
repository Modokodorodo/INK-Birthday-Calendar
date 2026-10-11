"""Household settings."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..auth import require_admin
from ..db import get_db
from ..schemas import SettingsIn, SettingsOut
from ..services import get_settings

router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(require_admin)])


@router.get("", response_model=SettingsOut)
def read_settings(db: Session = Depends(get_db)):
    return get_settings(db)


@router.put("", response_model=SettingsOut)
def update_settings(body: SettingsIn, db: Session = Depends(get_db)):
    s = get_settings(db)
    for k, v in body.model_dump().items():
        setattr(s, k, v)
    db.commit()
    return s
