"""FastAPI application: API, static fonts and the built web interface."""

from __future__ import annotations

import asyncio
import contextlib
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select

from . import backup
from .api import auth as auth_api
from .api import backup as backup_api
from .api import calendar as calendar_api
from .api import devices as devices_api
from .api import display as display_api
from .api import persons as persons_api
from .api import settings as settings_api
from .auth import ensure_admin
from .config import get_config
from .db import SessionLocal, run_migrations
from .models import Person
from .rendering.compose import FONT_DIR
from .rendering.pipeline import RenderPipeline
from .rendering.rasterizer import Rasterizer
from .sample_data import load_sample_data
from .services import get_settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s")
log = logging.getLogger("ink")


def init_database() -> None:
    cfg = get_config()
    run_migrations()
    with SessionLocal() as db:
        get_settings(db)
        ensure_admin(db)
        if cfg.sample_data and db.scalar(select(Person).limit(1)) is None:
            n = load_sample_data(db)
            log.info("Loaded %d sample records", n)


async def _daily_snapshots():
    while True:
        try:
            backup.daily_snapshot_if_needed()
        except Exception:  # pragma: no cover - never let backups kill the app
            log.exception("Daily snapshot failed")
        await asyncio.sleep(3600)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_database()
    cfg = get_config()
    rasterizer = Rasterizer(cfg.render_cache_dir, idle_timeout=cfg.browser_idle_seconds)
    app.state.pipeline = RenderPipeline(rasterizer)
    task = asyncio.create_task(_daily_snapshots())
    log.info("INK Calendar ready (data: %s)", get_config().data_dir)
    yield
    task.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await task
    await rasterizer.close()


app = FastAPI(title="INK Calendar", version="0.1.0", lifespan=lifespan)

for module in (auth_api, persons_api, calendar_api, settings_api, display_api, backup_api):
    app.include_router(module.router)
app.include_router(devices_api.admin)
app.include_router(devices_api.device_api)

_FIELD_NAMES = {
    "name": "Naam",
    "title": "Titel",
    "birthday_day": "Dag",
    "birthday_month": "Maand",
    "birth_year": "Geboortejaar",
    "start_date": "Datum",
    "end_date": "Einddatum",
    "start_time": "Tijdstip",
    "password": "Wachtwoord",
    "new_password": "Nieuw wachtwoord",
}


def _dutch_message(err: dict) -> str:
    kind, ctx = err.get("type", ""), err.get("ctx") or {}
    if kind == "value_error":
        return str(ctx.get("error", err.get("msg", ""))).removeprefix("Value error, ")
    if kind == "missing":
        return "Dit veld is verplicht"
    if kind == "string_too_short":
        return "Vul dit veld in" if ctx.get("min_length") == 1 else f"Minstens {ctx.get('min_length')} tekens"
    if kind == "string_too_long":
        return f"Maximaal {ctx.get('max_length')} tekens"
    if kind in ("greater_than_equal", "less_than_equal"):
        return "Waarde valt buiten het toegestane bereik"
    if kind.startswith(("date", "time")):
        return "Ongeldige datum of tijd"
    if kind in ("int_parsing", "float_parsing"):
        return "Vul een getal in"
    if kind == "literal_error":
        return "Ongeldige keuze"
    return err.get("msg", "Ongeldige waarde")


@app.exception_handler(RequestValidationError)
async def validation_handler(_request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        loc = [str(x) for x in err.get("loc", []) if x not in ("body", "query", "path")]
        field = loc[-1] if loc else None
        errors.append({"field": field, "message": _dutch_message(err)})
    first = errors[0] if errors else {"field": None, "message": "Ongeldige invoer"}
    label = _FIELD_NAMES.get(first["field"] or "")
    detail = f"{label}: {first['message']}" if label else first["message"]
    return JSONResponse(status_code=422, content={"detail": detail, "errors": errors})


@app.get("/api/health", tags=["system"])
def health():
    return {"status": "ok", "version": app.version}


app.mount("/fonts", StaticFiles(directory=FONT_DIR), name="fonts")

# Serve the built web interface (frontend/dist) when present.
_dist = get_config().frontend_dist
if (_dist / "index.html").is_file():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            return JSONResponse({"detail": "Not found"}, status_code=404)
        candidate = (_dist / path).resolve()
        if path and candidate.is_file() and _dist in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(_dist / "index.html")
