"""Device management (admin) and the device-facing API (token auth).

Device protocol (see API.md):
1. GET  /api/device/{id}/manifest  -> current image version + sleep schedule
2. GET  /api/device/{id}/image     -> image payload, only when version changed
3. POST /api/device/{id}/status    -> battery, signal, firmware, result
"""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import hash_token, new_device_token, require_admin, require_device
from ..db import get_db
from ..models import Device, utcnow
from ..rendering.profiles import PROFILES, get_profile
from ..rendering.rasterizer import RasterizerUnavailable
from ..schemas import DeviceCreated, DeviceIn, DeviceOut, DeviceStatusIn, DeviceUpdate
from ..services import (
    get_settings,
    load_records,
    next_refresh,
    render_options,
    sleep_seconds_until,
    today_local,
)

admin = APIRouter(prefix="/api/devices", tags=["devices"], dependencies=[Depends(require_admin)])
device_api = APIRouter(prefix="/api/device", tags=["device-api"])


def _apply_profile(dev: Device, key: str) -> None:
    if key not in PROFILES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Onbekend schermprofiel")
    p = PROFILES[key]
    dev.display_model, dev.width, dev.height, dev.color_mode = p.key, p.width, p.height, p.color_mode


def _get(db: Session, device_id: int) -> Device:
    dev = db.get(Device, device_id)
    if dev is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Apparaat niet gevonden")
    return dev


# --------------------------------------------------------------------------
# Admin


@admin.get("", response_model=list[DeviceOut])
def list_devices(db: Session = Depends(get_db)):
    return list(db.scalars(select(Device).order_by(Device.id)))


@admin.post("", response_model=DeviceCreated, status_code=status.HTTP_201_CREATED)
def create_device(body: DeviceIn, db: Session = Depends(get_db)):
    token = new_device_token()
    dev = Device(name=body.name.strip(), token_hash=hash_token(token))
    _apply_profile(dev, body.display_model)
    db.add(dev)
    db.commit()
    return DeviceCreated(**DeviceOut.model_validate(dev).model_dump(), token=token)


@admin.put("/{device_id}", response_model=DeviceOut)
def update_device(device_id: int, body: DeviceUpdate, db: Session = Depends(get_db)):
    dev = _get(db, device_id)
    if body.name is not None:
        dev.name = body.name.strip()
    if body.display_model is not None:
        _apply_profile(dev, body.display_model)
    db.commit()
    return dev


@admin.delete("/{device_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_device(device_id: int, db: Session = Depends(get_db)):
    db.delete(_get(db, device_id))
    db.commit()


@admin.post("/{device_id}/token", response_model=DeviceCreated)
def rotate_token(device_id: int, db: Session = Depends(get_db)):
    dev = _get(db, device_id)
    token = new_device_token()
    dev.token_hash = hash_token(token)
    db.commit()
    return DeviceCreated(**DeviceOut.model_validate(dev).model_dump(), token=token)


@admin.post("/{device_id}/refresh", response_model=DeviceOut)
def request_refresh(device_id: int, db: Session = Depends(get_db)):
    """Ask the device to redraw at its next wake-up, even if unchanged."""
    dev = _get(db, device_id)
    dev.refresh_requested = True
    db.commit()
    return dev


# --------------------------------------------------------------------------
# Device-facing


async def _render_for(request: Request, dev: Device, db: Session):
    settings = get_settings(db)
    persons, events = load_records(db)
    # Appearance (design, orientation, colours, period) comes from the
    # household settings; the device only contributes its panel hardware.
    opts = render_options(settings, today_local(settings), profile=dev.display_model)
    try:
        return await request.app.state.pipeline.render(persons, events, opts)
    except RasterizerUnavailable as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from None


@device_api.get("/{device_id}/manifest")
async def manifest(request: Request, dev: Device = Depends(require_device), db: Session = Depends(get_db)):
    settings = get_settings(db)
    result = await _render_for(request, dev, db)
    flip = settings.display_flip
    version = result.device_version(flip)
    wake = next_refresh(settings)
    profile = get_profile(dev.display_model)
    color_mode = result.document.color_mode
    dev.last_seen = utcnow()
    db.commit()
    base = f"/api/device/{dev.id}/image"
    return {
        "device_id": dev.id,
        "image_version": version,
        "changed": version != dev.last_image_version,
        "force_refresh": dev.refresh_requested,
        "width": profile.width,
        "height": profile.height,
        "color_mode": color_mode,
        "image": {
            "raw_url": f"{base}?format=raw",
            "png_url": f"{base}?format=png",
            "raw_format": "1bpp" if color_mode == "mono" else "4bpp-spectra6",
            "raw_size": len(result.device_raw(flip)),
        },
        "next_refresh": wake.isoformat(),
        "sleep_seconds": sleep_seconds_until(wake),
        "server_time": utcnow().isoformat() + "Z",
    }


@device_api.get("/{device_id}/image")
async def image(
    request: Request,
    format: Literal["raw", "png"] = "raw",
    dev: Device = Depends(require_device),
    db: Session = Depends(get_db),
):
    result = await _render_for(request, dev, db)
    flip = get_settings(db).display_flip
    version = result.device_version(flip)
    etag = f'"{version}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers={"ETag": etag})
    body = result.device_raw(flip) if format == "raw" else result.device_png(flip)
    media = "application/octet-stream" if format == "raw" else "image/png"
    return Response(
        body,
        media_type=media,
        headers={"ETag": etag, "X-Image-Version": version, "Content-Length": str(len(body))},
    )


@device_api.post("/{device_id}/status")
def report_status(body: DeviceStatusIn, dev: Device = Depends(require_device), db: Session = Depends(get_db)):
    now = utcnow()
    dev.last_seen = now
    for field in ("battery_level", "battery_voltage", "rssi", "firmware_version"):
        value = getattr(body, field)
        if value is not None:
            setattr(dev, field, value)
    dev.last_error = body.error
    if body.displayed and not body.error:
        dev.last_refresh = now
        dev.refresh_requested = False
        if body.image_version:
            dev.last_image_version = body.image_version
    db.commit()
    return {"ok": True}
