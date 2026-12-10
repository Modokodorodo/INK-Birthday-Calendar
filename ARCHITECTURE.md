# Architecture

## Overview

```
 ┌──────────── Browser (React, Dutch UI) ────────────┐
 │ Overzicht · Personen · Kalender · Display · Inst. │
 └──────────────┬────────────────────────────────────┘
                │ JSON (session cookie)
 ┌──────────────▼──────────────── FastAPI ────────────────────────────────┐
 │ api/*  ──► services ──► calendar engine (pure)                         │
 │                          occurrences → timeline → planner              │
 │                                   │                                    │
 │                         rendering/compose  (Jinja2 HTML, fixed metrics)│
 │                                   │                                    │
 │                         rasterizer (headless Chromium via Playwright)  │
 │                                   │                                    │
 │                         adapters (mono 1-bit │ Spectra 6 4-bit)        │
 │        ┌──────────────────────────┴───────────────┐                    │
 │   /api/preview (PNG, simulator)       /api/device/{id}/image (raw/PNG) │
 └────────┬───────────────────────────────────────────┬───────────────────┘
          │ SQLite (WAL) in /data + daily snapshots    │ bearer token
          ▼                                            ▼
     data/ink.db                                ESP32-S3 + e-paper
```

One process, one SQLite file, one bundled headless browser. No external services.

## Key decisions

| Decision | Rationale |
|---|---|
| **Render HTML/CSS with Chromium, server-side** | Real typography (variable fonts, kerning, ellipsis) with no layout code on the MCU. The same pipeline produces the simulator PNG and the device payload, so preview and production can't drift. |
| **Pure, framework-free calendar engine** | `app/calendar` takes plain records and returns plain data, so it's testable without DB or browser. ORM adapters live at the edge. |
| **Planner with fixed row metrics** | Rows have fixed heights from the variant's `Density`. The planner can then decide exactly what fits, before rendering, deterministically and in unit tests. No measure-render-retry loop. |
| **Pure palette colours in templates** | Quantization for colour panels is lossless; 1-bit output uses a hard threshold (crisper than dithering for text). |
| **Separate adapters per panel family** | Monochrome and Spectra 6 differ in encoding and colour codes; profiles describe panels and adapters handle conversion. |
| **SQLite + Alembic** | Zero administration, trivially backed up, plenty for two users. Migrations run at startup. |
| **Server decides the sleep duration** | The device needs no clock. DST and timezone logic live in one place (Python `zoneinfo`). |
| **Single admin account** | Two adults in one household share it; simpler than user management. |

## Time handling

- All event dates are **calendar dates** and times are **local wall-clock times**
  in the household timezone (a setting). Nothing is stored as UTC instants.
  An event at 19:00 stays at 19:00 across DST changes, and a birthday is a date,
  not an instant.
- "Today" is always computed in the household timezone (`services.today_local`),
  never from server time. Changing the timezone setting only shifts when "today"
  rolls over; no data needs migrating.
- Device wake-ups are anchored to wall-clock `daily_refresh_time` (default 04:00)
  and converted to a sleep duration using UTC arithmetic. The night clocks change
  correctly yields 23 h or 25 h (`tests/test_services.py`).

## Calendar engine (`backend/app/calendar`)

1. **Occurrences:** persons and events are expanded over a date range.
   - Birthdays are always annual. Age = year − birth year, only when the year is
     known, `show_age` is on and ages are enabled globally. No "0 years".
   - **29 February** in non-leap years falls on 28 Feb or 1 Mar (setting
     `leap_day_rule`). This applies to birthdays and to yearly events. Simple
     `FREQ=YEARLY` rules use our own expansion for this reason, because RFC 5545
     would skip non-leap years.
   - Other recurrences use RFC 5545 RRULEs via `python-dateutil`
     (e.g. `FREQ=MONTHLY;BYDAY=1TU`, `FREQ=YEARLY;BYMONTH=5;BYDAY=2SU`).
   - Anniversaries: count = occurrence year − start year, when
     `show_anniversary_count` is set.
   - Multi-day events keep their duration on every recurrence.
   - Built-in holidays (BE/NL, including Easter-based ones) are computed, not stored.
   - **Deduplication:** a birthday *event* linked to (or named after) a person who
     already has that birthday is dropped. A manually entered holiday replaces the
     built-in one with the same name and date.
2. **Timeline:** occurrences are grouped per day in
   `[today − past_days, today + horizon]`. Today's group always exists. Each
   multi-day event appears exactly once: under today when ongoing ("dag 3 van 8"),
   at its start date otherwise, or at the window start if it began earlier.
3. **Planner:** see below.

## Adaptive layout & overflow strategy

Inputs: the timeline, the body height budget of the chosen variant/orientation,
and that variant's densities (`spacious → comfortable → compact → tight`), each
with a body font size and fixed row heights.

**Names are never cut off to save space.** Before planning, every title is
measured with the real fonts (`rendering/measure.py`: Pillow/FreeType with the
same variable-font weight and optical size as Chromium, within ~2%; a 3% margin
is kept). A title that does not fit next to its icon, time and age gets a
**second line**, and the planner counts the taller row. Only text that does
not fit on two lines is ellipsized; a single over-long word breaks rather than
disappearing. Portrait layouts put the date in a small header above each day
instead of a column, so titles get the full width. In landscape, the date
column is exactly as wide as its widest label. `tests/test_layout_fit.py`
renders every design × orientation × text size in Chromium and fails on any
clipped title or overflowing list.

1. Densities whose font is below the **minimum readable size** (setting,
   default 15 px) × the **text size** setting are never used. 130 % therefore
   means "never smaller than 130 % of the minimum": larger text, fewer items.
   If no density qualifies, the largest is used.
2. Use the **most spacious** density at which the past window, today and the
   configured future window (default 31 days) all fit.
   - With *adaptive window* on, remaining space is filled with further upcoming
     days, up to `max_future_days` (default 90). Few events give generous
     spacing and more upcoming days.
3. If nothing fits even at the most compact density:
   1. **Shrink the future window:** keep the nearest upcoming days first; the
      last visible day may be partial with a "+N meer" row.
   2. If fewer than 2 upcoming days would remain, **drop past days**, oldest
      first. The 5-day past window only shrinks under real pressure.
   3. If today alone doesn't fit, show as many entries as possible plus
      **"+N meer vandaag"**. Today's events are never hidden silently.
4. Entries inside the configured window that didn't fit are counted and shown
   in the footer ("+7 meer tot 10 nov").

Variant C shows today in a separate panel. Its text steps down in size, never
below the minimum, until all of today's entries fit. In portrait the panel
also grows at the expense of the list when today is busy. The applied steps are returned to the
simulator ("Automatische indeling: periode ingekort tot wat past").

## Rendering pipeline (`backend/app/rendering`)

- `compose.py` runs engine → planner → view model → Jinja2 template. Group heights
  and margins are computed in Python and written into the HTML, so the template
  cannot drift from the plan.
- `rasterizer.py` holds one headless Chromium. Each page is written to
  a temp file and loaded via `file://`, so the bundled OFL fonts (Fraunces, Inter,
  Space Grotesk) load offline. Renders are serialized; Chromium starts lazily and
  stops after `INK_BROWSER_IDLE_SECONDS` (default 120) without renders, so a
  small always-on host only pays its ~70 MB while rendering.
- `pipeline.py` keeps an LRU cache keyed by hash(HTML, size, colour mode). The
  device **image version** is a hash of the encoded payload, so identical days
  never trigger a panel refresh.
- `adapters.py`:
  - `Mono1Adapter`: grayscale threshold → 1-bit; payload 1 bpp, MSB first,
    bit set = white (48,000 bytes for 800×480).
  - `Spectra6Adapter`: nearest of 6 pure colours (optional Floyd–Steinberg);
    payload 4 bpp with Waveshare codes black 0, white 1, yellow 2, red 3,
    blue 5, green 6 (192,000 bytes).
  - Preview modes: *exact* (palette colours) or *paper* (approximate panel colours).
- **Black-and-white mode** (`color_mode=mono`) works on every panel; colour
  accents then become black.
- **Orientation:** layouts are rendered upright (480×800 for portrait) for the
  simulator and rotated −90° for the device, because panels are addressed in
  their native landscape orientation.

### Layout variants

| | Character | Today |
|---|---|---|
| **A · Minimal Editorial** (default) | Big serif date at left, hairline rule, serif list | Accent bar, larger serif names |
| **B · Modern Timeline** | Header date, vertical axis with nodes | Inverted contrast band |
| **C · Contemporary Typography** | Oversized grotesque numerals | Black panel with its own row budget |

Past items are de-emphasized typographically (smaller, italic or lighter, outlined
numerals) rather than with grey, which a 1-bit panel can't show.

## Security model

- Trusted LAN by default; the README warns against exposing the port.
- Admin: scrypt password hash (stdlib), signed HTTP-only session cookie with a
  password fingerprint, so changing the password logs out other sessions.
- Devices: per-device random token (`ink_…`), stored as SHA-256, compared in
  constant time, scoped to that device's three endpoints, rotatable. Devices
  can't call any admin endpoint.
- Inputs are validated with Pydantic (Dutch messages); templates auto-escape.
- Secrets come from the environment or are generated into `data/secret.key`
  (mode 600). Nothing is hardcoded.
- Data-loss protection: confirmation dialogs, daily snapshots, and a snapshot
  before every restore.

## Future integrations

Calendar sync is **not implemented**; the data model is ready for it:

- `Event.source` (`manual`, `sample`, later e.g. `ics:<feed-id>`, `caldav:<id>`) and
  `Event.external_id` (the source UID) allow idempotent, **read-only** upserts:
  imported events are replaced on each sync and never written back.
- Proposed interface (`app/integrations/`):

  ```python
  class CalendarSource(Protocol):
      key: str                                 # "ics:family"
      def fetch(self, start: date, end: date) -> Iterable[ExternalEvent]: ...

  @dataclass
  class SyncFilter:
      calendars: set[str] | None               # selected calendar IDs
      include_keywords: list[str]              # title must contain one of these
      exclude_keywords: list[str]
      event_types: set[str] | None             # e.g. only birthdays/holidays
      include_recurring: bool = True
  ```

  A sync job maps `ExternalEvent` (with RRULE preserved) to `Event` rows, applies
  the filter, upserts by `(source, external_id)` and deletes rows of that source
  that disappeared. Duplicate birthdays are already removed by the engine's
  `dedupe()`.
- Sources, in suggested order: **ICS feeds** (simplest; covers Google, iCloud and
  Outlook "secret address" links), then **CalDAV** (iCloud, Nextcloud), then the
  Google/Microsoft Graph APIs (need OAuth, so last).
- **Home Assistant** (optional, never a dependency): a REST sensor on
  `/api/calendar/overview`, and/or an HA calendar feed imported as an ICS source.
  A future MQTT discovery publisher could expose the device battery level.

## Other possible improvements

- Partial refresh / fast mode for panels that support it.
- Weather or a quote in the footer (strictly optional, no clutter).
- Multiple households or users; per-user ICS export of the merged calendar.
- OTA firmware updates through the manifest (see firmware/README.md).
- PWA manifest for an app-like icon on phones.
