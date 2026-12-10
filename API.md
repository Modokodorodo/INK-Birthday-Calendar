# API

Base URL: `http://<server>:8000`. All bodies are JSON. Interactive OpenAPI docs
are at `/docs`.

Errors look like `{"detail": "<Dutch message>"}`. Validation errors (422) also
include `"errors": [{"field": "...", "message": "..."}]`.

## Authentication

| Who | How |
|---|---|
| Web UI / admin | `POST /api/auth/login` sets an HTTP-only session cookie (`ink_session`, 30 days). |
| Device | `Authorization: Bearer <device token>` (or `?token=` as a fallback). Valid only for that device's endpoints. |

Public endpoints: `/api/health`, `/api/auth/*`, `/fonts/*`. Everything else
requires the admin session, except the device endpoints.

```http
POST /api/auth/login     {"username": "admin", "password": "…"}
POST /api/auth/logout
GET  /api/auth/me        → {"authenticated": true, "username": "admin", "auth_enabled": true}
POST /api/auth/password  {"current_password": "…", "new_password": "…(≥ 8)"}
```

## Persons

```http
GET    /api/persons?q=emma&sort=upcoming|name
POST   /api/persons
GET    /api/persons/{id}
PUT    /api/persons/{id}
DELETE /api/persons/{id}
```

Body:

```json
{ "name": "Emma Janssens", "birthday_month": 3, "birthday_day": 21,
  "birth_year": 1991, "category": "Vrienden", "show_age": true, "notes": null }
```

`birth_year` is optional. Responses also contain `next_birthday`, `days_until`
and `turns` (age at the next birthday, or `null`).

Possible duplicates (same name ignoring case, accents, punctuation and spaces;
or the same birthday with a near-identical name):

```http
GET /api/persons/duplicates          → [{"reason": "Zelfde naam", "persons": [Person, …]}, …]
GET /api/persons/similar?name=…&birthday_month=…&birthday_day=…&exclude_id=…
                                     → the same shape, one person per entry (checked before saving)
```

## Calendar events

```http
GET    /api/calendar/events?q=…&type=vacation
POST   /api/calendar/events
GET    /api/calendar/events/{id}
PUT    /api/calendar/events/{id}
DELETE /api/calendar/events/{id}
```

```json
{
  "title": "Trouwdag Tom & Sofie",
  "event_type": "anniversary",          // birthday|anniversary|holiday|vacation|event|reminder|custom
  "start_date": "2014-06-14",
  "end_date": null,                      // inclusive, for multi-day events
  "all_day": true,
  "start_time": null,                    // "19:30" when all_day is false
  "recurrence_rule": "FREQ=YEARLY",      // RFC 5545 RRULE body, or null
  "related_person_id": null,
  "show_anniversary_count": true,
  "description": null,
  "category": null
}
```

Computed views:

```http
GET /api/calendar/occurrences?start=2026-10-01&end=2026-12-31   (max 400 days)
GET /api/calendar/overview[?date=YYYY-MM-DD]
```

An occurrence: `{key, date, end_date, title, event_type, years, time, person_id, event_id, category, source, days_until}`.
Keys: `p<person>-<year>`, `e<event>-<date>`, `h-<region>-<date>`.

## Settings

```http
GET /api/settings
PUT /api/settings      (full object)
```

Fields: `timezone`, `language` (`nl`/`en`, display only), `display_title`,
`past_days` (0–14), `future_days` (1–120), `adaptive_window`, `max_future_days`,
`display_theme` (`minimal`/`timeline`/`typographic`), `display_orientation`,
`display_flip` (rotate the device image 180°),
`display_profile`, `color_mode` (`auto`/`mono`), `font_scale` (0.8–1.3),
`min_font_px`, `show_ages`, `leap_day_rule` (`feb28`/`mar1`), `holiday_region`
(`none`/`BE`/`NL`), `daily_refresh_time` (`HH:MM`), `refresh_interval_minutes`
(15–1440), `categories`.

## Display simulator

```http
GET /api/preview          → image/png
GET /api/preview/plan     → layout decisions (JSON)
GET /api/preview/html     → raw layout HTML
GET /api/display/options  → profiles, variants, regions, languages, timezones
GET /api/display/presets  → interesting dates (today, Christmas, 1 Jan, 29 Feb, busiest, quietest)
```

Preview parameters (all optional; defaults come from settings): `date`,
`variant`, `orientation`, `profile`, `color_mode` (`auto`/`mono`),
`look` (`exact`/`paper`), `dither`, `font_scale`, `past_days`, `future_days`,
`download` (adds `Content-Disposition`).

## Devices (admin)

A device only describes its panel hardware (`display_model`). Its appearance
(design, orientation, 180° flip, colour mode, typography, period) comes from
the settings, so every change on the Display page applies to all devices.

```http
GET    /api/devices
POST   /api/devices                {"name": "Badkamerdeur", "display_model": "SEEED_EE04_7_3_SPECTRA6"}
                                   → device + "token" (shown once)
PUT    /api/devices/{id}           {"name"?, "display_model"?}
DELETE /api/devices/{id}
POST   /api/devices/{id}/token     → new token; the old one stops working
POST   /api/devices/{id}/refresh   → force a redraw at the next wake-up
```

## Device protocol

Each wake-up costs one small request when nothing changed:

```
1. GET  /api/device/{id}/manifest
2. GET  /api/device/{id}/image?format=raw     only if image_version != last drawn
                                                 (or force_refresh is true)
3. POST /api/device/{id}/status
4. deep sleep for sleep_seconds
```

### `GET /api/device/{id}/manifest`

```json
{
  "device_id": 1,
  "image_version": "a4ab793c183fa400",
  "changed": true,
  "force_refresh": false,
  "width": 800,
  "height": 480,
  "color_mode": "mono",
  "image": {
    "raw_url": "/api/device/1/image?format=raw",
    "png_url": "/api/device/1/image?format=png",
    "raw_format": "1bpp",
    "raw_size": 48000
  },
  "next_refresh": "2026-10-12T04:00:00+02:00",
  "sleep_seconds": 19523,
  "server_time": "2026-10-11T20:34:37Z"
}
```

- `image_version` is a content hash of the payload. Compare it with the version
  stored on the device; skip download and panel refresh when equal.
- `changed` compares with the last version the device *reported as displayed*.
- `sleep_seconds` runs until the next scheduled refresh in the household
  timezone (DST-aware, minimum 60).

### `GET /api/device/{id}/image?format=raw|png`

- `raw` (default), `application/octet-stream`, always in the panel's native
  orientation (width × height from the manifest):
  - `1bpp` (mono): row-major, 8 px per byte, MSB = leftmost pixel, **bit set = white**.
  - `4bpp-spectra6`: 2 px per byte, high nibble = left pixel. Codes:
    black `0x0`, white `0x1`, yellow `0x2`, red `0x3`, blue `0x5`, green `0x6`.
- `png`: the same image as a 1-bit or palette PNG (for drivers that decode PNG).
- Sends `ETag: "<version>"` and honours `If-None-Match` (304).

### `POST /api/device/{id}/status`

```json
{ "battery_level": 87, "battery_voltage": 3.98, "rssi": -61,
  "firmware_version": "0.1.0", "image_version": "a4ab793c183fa400",
  "displayed": true, "error": null }
```

All fields are optional. `displayed: true` marks the image as shown and clears a
pending refresh request. `error` is shown in the web UI.

## Backup

```http
GET  /api/backup/export              → JSON download
POST /api/backup/import              multipart file=<export.json>; replaces all data (snapshot first)
GET  /api/backup/snapshots
POST /api/backup/snapshots           → {"name": "ink-…-manual.db"}
GET  /api/backup/snapshots/{name}    → SQLite file
POST   /api/backup/sample-data       → {"added": n}
DELETE /api/backup/sample-data       → {"removed": n}; only the fictional persons/events (snapshot first)
```

## System

```http
GET /api/health   → {"status": "ok", "version": "0.1.0"}
```
