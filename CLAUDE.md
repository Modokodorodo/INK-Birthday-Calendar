# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

INK Calendar: a self-hosted birthday/events calendar rendered as images for a battery-powered ESP32-S3 e-ink panel, managed from a local web UI. Everything must work without hardware: the browser simulator uses the same rendering pipeline as the device.

Language rule: **all user-facing text is Dutch** (web UI, API error messages, display strings default to `nl`). Code, comments and docs are English.

## Commands

Backend (Python 3.12, from `backend/`):

```bash
/opt/homebrew/bin/python3.12 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium        # required for PNG rendering
.venv/bin/uvicorn app.main:app --reload --port 8000    # migrations run automatically at startup
.venv/bin/pytest                                       # all tests
.venv/bin/pytest tests/test_file.py::test_name         # single test
.venv/bin/alembic revision -m "msg"                    # new migration (write upgrade/downgrade by hand)
.venv/bin/python -m app.cli reset-password|snapshot|load-sample-data
```

Tests (`backend/tests`) set `INK_*` env vars in `conftest.py` *before* importing `app`, because config and the DB engine are created at import time. PNG render tests skip automatically if Chromium is missing.

Useful env vars (see `.env.example`, loaded from repo root or `backend/.env`): `INK_DATA_DIR` (default `./data`), `INK_ADMIN_PASSWORD`, `INK_SAMPLE_DATA=true` (seed fictional data into an empty DB), `INK_AUTH_ENABLED=false` (dev only).

Frontend (from `frontend/`): `npm run dev` (Vite on :5173, proxies `/api` and `/fonts` to `INK_BACKEND` or `http://127.0.0.1:8000`), `npm run build`, `npm run typecheck`. In production FastAPI serves `frontend/dist` itself (SPA fallback in `app/main.py`).

## Architecture

### Rendering pipeline (single path for preview and device)

`app/calendar/` (pure, no DB/web) → `app/rendering/compose.py` → `rasterizer.py` (Playwright Chromium) → `adapters.py` (panel-specific).

1. **Occurrences** (`calendar/occurrences.py`): persons and events are converted to plain `PersonRecord`/`EventRecord` (`from_orm_*`) and expanded into `Occurrence`s for a date range. Simple `FREQ=YEARLY` rules use a custom implementation so Feb 29 follows the `leap_day_rule` setting; other rules go through `dateutil.rrule`. Built-in BE/NL holidays are computed (`holidays.py`), never stored. `dedupe()` drops birthday events duplicating a person's birthday and built-in holidays duplicated by manual ones.
2. **Timeline** (`timeline.py`): groups occurrences per day around "today". Today's group always exists. Each multi-day event appears exactly once (ongoing ones are placed under today).
3. **Planner** (`planner.py`): picks a `Density` and decides which day groups and rows fit in the body height budget. Rows are one or two lines: `compose.py` passes a `lines_fn` that measures titles with the real fonts (`rendering/measure.py`) and wraps those that don't fit. Portrait uses date headers (`header_h`); landscape uses a date column whose width is measured. Overflow order (documented in ARCHITECTURE.md): most spacious density that fits (never below `min_font_px`), then shrink the future window, then drop past days, then truncate today with an explicit "+N meer" row. Today is never hidden silently. With `adaptive`, leftover space is filled with days beyond `future_days` up to `max_future_days`.
4. **Variants** (`rendering/variants.py` + `templates/*.html.j2`): `minimal` (A, default), `timeline` (B), `typographic` (C). **Critical coupling:** the planner's math is exact only because templates use the same numbers. Group heights and margins are precomputed in Python (`group_height`, `group_margins`) and rows use `--ih`/`--tih`/`--tpad` from the chosen `Density`. When changing a template's vertical layout, change the variant's frame/density metrics too. When changing fonts or horizontal spacing of rows, update the variant's `RowStyle`/`row_width` so measuring stays correct. `tests/test_layout_fit.py` (Chromium) catches mismatches. Variant C renders today in a separate panel: its densities have zero today heights, and `Variant.frame()` can grow the portrait panel at the list's expense.
5. **Rasterize**: HTML is written to the render cache dir and loaded via `file://`, so the bundled fonts in `rendering/fonts/` load offline. One browser is started lazily, stopped after `INK_BROWSER_IDLE_SECONDS` without renders (an idle watcher in `rasterizer.py`; renders in flight block the shutdown) and closed in the app lifespan. The Home Assistant add-on is `ink_calendar/` + `repository.yaml`: its image is the Dockerfile's `addon` stage, published to GHCR by `.github/workflows/addon.yml` when `version` in `ink_calendar/config.yaml` changes on `main` (that version is the image tag; Docker Compose builds the `app` stage).
6. **Adapters**: templates only use pure palette colours (`#000/#fff/#f00/#ff0/#00f/#0f0`; mono maps accents to black). `Mono1Adapter` thresholds to 1-bit and encodes 1bpp MSB-first with bit=white. `Spectra6Adapter` quantizes to 6 colours and encodes 4bpp with Waveshare colour codes (unverified on hardware). Portrait layouts render upright for preview and are rotated −90° for the device (panels are addressed in native landscape).

`RenderPipeline` caches results by a hash of the HTML + size + colour mode. The device `image_version` is a hash of the encoded payload, used for the manifest `changed` flag and ETag/304.

### Backend layout

- `app/main.py`: app factory and lifespan (migrations, default settings row, admin account bootstrap, optional sample data, hourly daily-snapshot task). It also has a custom 422 handler that turns Pydantic errors into Dutch `{"detail", "errors"}`; schema validators raise Dutch `ValueError` messages that surface there.
- `app/api/*`: routers. Everything requires an admin session cookie except `/api/auth/*`, `/api/health`, `/fonts`, and the device API `/api/device/{id}/{manifest,image,status}`, which uses per-device bearer tokens (only SHA-256 hashes are stored; the token is shown once on create/rotate).
- `ApplicationSettings` is a single row (`id=1`) accessed via `services.get_settings()`. `services.render_options()` turns settings plus query overrides into `RenderOptions`. Devices only store panel hardware (`display_model`); their appearance (design, orientation, `display_flip`, colours, typography) always comes from settings, which the Display page edits.
- Time handling: dates and times are wall-clock values in the household timezone. "Today" is always `services.today_local(settings)`, never server time. `next_refresh()` schedules device wake-ups DST-safely.
- Don't use `from __future__ import annotations` in router modules that use class-based dependencies (`PreviewParams`): FastAPI then can't resolve the type hints.
- Migrations are hand-written in `backend/alembic/versions/` and must stay in sync with `app/models.py`.
- Backups (`app/backup.py`): SQLite snapshots in `<data>/backups` (daily, before restore/sample load, on demand; keeps 30). JSON export/import re-validates through the API schemas.

### Frontend

React + TypeScript + Tailwind (v3, custom `paper`/`ink`/`accent` palette, Fraunces + Inter served from the backend's `/fonts`). `lib/api.ts` is a fetch wrapper that surfaces the backend's Dutch `detail` messages. `lib/settings.tsx` shares settings and display options app-wide. `components/feedback.tsx` provides `useToast`/`useConfirm` (destructive actions must confirm). `Modal` is a bottom sheet on mobile and a dialog on desktop. Routes are Dutch: `/`, `/personen`, `/kalender`, `/display`, `/instellingen`.

### Firmware

`firmware/` is a PlatformIO (Arduino) project implementing the wake → manifest → download-if-changed → draw → status → deep-sleep cycle behind a `DisplayDriver` interface. The verified target is env `xiao-ee04-spectra6`: Seeed XIAO EE04 board + 7.3" Spectra 6, driver `Ee04Spectra6Display.cpp`, pins and init sequence taken from Seeed_GFX, server profile `SEEED_EE04_7_3_SPECTRA6`. Other panels use env `esp32-s3` with `NullDisplay`; take pinouts from vendor sources, never guess them. Payload formats are defined in API.md and must match `rendering/adapters.py`. Wi-Fi credentials and tokens live only in the board's NVS (serial console: `set`, `show`, `test`, `run`); never put them in files. Bring-up notes are in HARDWARE.md.

User docs: README.md (deploy/backup), DEVELOPMENT.md, ARCHITECTURE.md (decisions, overflow strategy, future integrations), API.md, HARDWARE.md.
