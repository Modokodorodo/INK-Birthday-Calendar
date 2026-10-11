# Development

## Prerequisites

- Python **3.11+** (3.12 recommended)
- Node.js **20+**
- macOS/Linux/WSL. On macOS: `brew install python@3.12 node`

## First-time setup

```bash
# Backend
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m playwright install chromium   # headless browser used for rendering

# Frontend
cd ../frontend
npm install
```

## Running locally

Two terminals:

```bash
# 1. API on :8000 (applies migrations automatically; sample data for a quick start)
cd backend
INK_SAMPLE_DATA=true INK_ADMIN_PASSWORD=dev-password .venv/bin/uvicorn app.main:app --reload --port 8000

# 2. Web UI on :5173 with hot reload (proxies /api and /fonts to :8000)
cd frontend
npm run dev
```

Open http://localhost:5173 and log in as `admin` / `dev-password`. Data goes to
`./data/` in the repository root (git-ignored). Delete that folder to start over.

To skip the login during development, add `INK_AUTH_ENABLED=false`.

Production-like single process: `npm run build` in `frontend/`, then start only
the backend. FastAPI serves `frontend/dist` at http://localhost:8000.

## VS Code

The repository includes a `.vscode/` folder:

- **Recommended extensions:** Python, Debugpy, Tailwind CSS IntelliSense, Jinja,
  PlatformIO. Accept the prompt when opening the folder.
- **Run → "Backend (FastAPI)"** starts the API under the debugger with sample data.
- **Terminal → Run Task → "Dev: backend + frontend"** starts both dev servers.
- **Testing panel:** pytest is pre-configured (`backend/tests`).
- The Python interpreter is set to `backend/.venv`.

## Tests

```bash
cd backend
.venv/bin/pytest                        # everything (~2 s)
.venv/bin/pytest tests/test_planner.py  # one file
.venv/bin/pytest -k leap                # by keyword
```

| File | Covers |
|---|---|
| `test_dates.py` | leap years, Feb 29 rules, Easter, BE/NL holidays, year boundaries |
| `test_occurrences.py` | ages, missing birth years, yearly/monthly/weekly rules, multi-day, deduplication, sorting |
| `test_timeline.py` | window bounds, multi-day placement |
| `test_planner.py` | adaptive layout, minimum font size, stress tests (60 birthdays on one day) |
| `test_services.py` | refresh scheduling across DST transitions |
| `test_rendering.py` | all variants × orientations × special dates, adapters, real PNG renders |
| `test_api.py` | auth, CRUD, Dutch validation messages, devices, backup round trip |

PNG tests are skipped automatically when Chromium is not installed.

Frontend type check: `cd frontend && npm run typecheck`.

## Working on display layouts

- Templates: `backend/app/rendering/templates/*.html.j2`; geometry and row
  metrics: `backend/app/rendering/variants.py`.
- **Keep them in sync.** The planner computes heights from the variant's
  `Density` metrics and the templates must use exactly those heights (they are
  passed in as CSS variables and per-group `height`/`margin-top`). If you change
  vertical spacing in CSS, change the metrics too, or rows will be clipped.
- Use only the pure palette colours (`#000`, `#fff`, `#f00`, `#ff0`, `#00f`,
  `#0f0`) via the CSS variables in `_base.html.j2`.
- Fast iteration: open `http://localhost:8000/api/preview/html?date=2027-03-21&variant=timeline`
  in a browser (raw HTML), or use the simulator page with *Exacte pixels* and 200% zoom.

## Database migrations

Models are in `backend/app/models.py`; migrations are hand-written in
`backend/alembic/versions/`.

```bash
cd backend
.venv/bin/alembic revision -m "add something"   # then fill in upgrade()/downgrade()
.venv/bin/alembic upgrade head                   # also runs automatically at startup
```

SQLite needs batch mode for column changes (`with op.batch_alter_table(...)`);
`render_as_batch` is enabled in `alembic/env.py`.

## Maintenance CLI

```bash
.venv/bin/python -m app.cli reset-password
.venv/bin/python -m app.cli snapshot
.venv/bin/python -m app.cli load-sample-data
```

## Project layout

```
backend/
  app/calendar/     pure calendar engine (no DB, no web): dates, holidays,
                    occurrences, timeline, planner
  app/rendering/    compose (HTML), rasterizer (Chromium), adapters, profiles,
                    variants, templates, bundled fonts (OFL)
  app/api/          FastAPI routers
  alembic/          migrations
  tests/
frontend/src/       React app (pages/, components/, lib/)
firmware/           ESP32-S3 PlatformIO skeleton
```
