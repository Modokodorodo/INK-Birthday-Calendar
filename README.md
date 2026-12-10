# INK Calendar

A self-hosted birthday and events calendar shown on an e-ink screen. You manage
birthdays, anniversaries, holidays and plans in a simple local web app (Dutch
interface). A battery-powered ESP32-S3 with an e-paper panel shows an elegant,
always-visible overview.

- **Local-first:** runs on a home server; no cloud account or internet needed.
- **Works without hardware:** the browser simulator shows the exact image a panel
  would receive.
- **Three layouts:** A · Minimal Editorial (default), B · Modern Timeline and
  C · Contemporary Typography, each in landscape and portrait.
- **Panels:** 800×480 monochrome (TRMNL OG) and six-colour Spectra 6 (Waveshare 7.3″).

| Document | Contents |
|---|---|
| [DEVELOPMENT.md](DEVELOPMENT.md) | Local development, VS Code, tests |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Design decisions, calendar engine, rendering, overflow strategy |
| [API.md](API.md) | HTTP API and device protocol |
| [HARDWARE.md](HARDWARE.md) | Hardware assumptions, image formats, firmware integration |

---

## Quick start with Docker (recommended)

Requirements: Docker with Docker Compose v2.24 or newer, on any home server
(x86-64 or ARM64; a Raspberry Pi 4/5 with 2 GB RAM or more is fine).

```bash
git clone <this repository> ink-calendar && cd ink-calendar
cp .env.example .env          # set INK_ADMIN_PASSWORD
mkdir -p data                 # database, backups and secrets live here
docker compose up -d --build
```

Open `http://<server-ip>:8000` and log in as **admin** with the password from `.env`.
If you did not set one, a random password is printed once in the log:
`docker compose logs ink-calendar | grep password`.

To try the display designs with realistic data, either set `INK_SAMPLE_DATA=true`
before the first start, or go to *Instellingen → Geavanceerd → Voorbeeldgegevens laden*.

Useful commands:

```bash
docker compose logs -f                     # follow the logs
docker compose pull && docker compose up -d --build   # update after git pull
docker compose exec ink-calendar python -m app.cli reset-password
```

The container restarts automatically, rotates its logs, and runs as your user
(`INK_UID`/`INK_GID`, default 1000) so `./data` stays owned by you.

## Configuration

All settings are optional environment variables (`.env`):

| Variable | Default | Meaning |
|---|---|---|
| `INK_ADMIN_PASSWORD` | random, logged once | Initial admin password (only used when no account exists yet) |
| `INK_PORT` | `8000` | Port published by Docker Compose |
| `INK_DATA_DIR` | `./data` (`/data` in Docker) | Database, secret key, snapshots, render cache |
| `INK_SAMPLE_DATA` | `false` | Load fictional sample data into an empty database |
| `INK_AUTH_ENABLED` | `true` | Set `false` only for local development |
| `INK_BROWSER_IDLE_SECONDS` | `120` | Stop headless Chromium after this many seconds without renders (`0` = keep running) |
| `INK_SECRET_KEY` | generated in `data/secret.key` | Session signing key |
| `TZ` | `Europe/Brussels` | Container timezone (the app uses the timezone from *Instellingen*) |

Everything else (timezone, calendar window, holidays, layout, refresh schedule)
is set in the web interface.

## Backups

- **Automatic:** a consistent SQLite snapshot is written daily to `data/backups/`,
  and also before every restore and before loading sample data. The 30 most
  recent are kept.
- **Export:** *Instellingen → Geavanceerd → Back-up → Exporteren* downloads a JSON
  file with all persons, events and settings. Keep a copy off the server.
- **Restore:** *Terugzetten…* replaces all data with an exported JSON file. A
  snapshot is taken first, so a restore can be undone.
- **Full restore from a snapshot:** stop the app, copy a snapshot over
  `data/ink.db`, then start again:

  ```bash
  docker compose stop
  cp data/backups/ink-20261011-040000-daily.db data/ink.db
  docker compose start
  ```

Backing up the whole `data/` folder (for example with your NAS backup) covers everything.

## Forgot the password?

```bash
docker compose exec ink-calendar python -m app.cli reset-password
# without Docker: cd backend && .venv/bin/python -m app.cli reset-password
```

## Security notes

INK Calendar is designed for a trusted home network. Admin passwords are hashed
with scrypt and sessions are signed, HTTP-only cookies. Each device has its own
token, which is stored only as a hash and can be rotated. **Do not expose the
port to the internet.** For remote access, use a VPN (WireGuard, Tailscale)
instead of port forwarding.

## Connecting a display

1. *Display → Apparaten → Apparaat koppelen* creates a device and shows its ID
   and token once.
2. Flash the firmware (`firmware/`) and enter Wi-Fi, server URL, ID and token
   via the serial console (see [firmware/README.md](firmware/README.md)).
3. The device wakes once a day (configurable), downloads a new image only when
   it changed, and reports battery and signal.

The firmware's panel driver is deliberately a placeholder until the hardware is
final; see [HARDWARE.md](HARDWARE.md).

## Home Assistant

Not required, but Home Assistant OS / Supervised can run the server as an add-on
(64-bit only: `aarch64` or `amd64`). It idles at about 80 MB of memory because
headless Chromium only runs while rendering (`INK_BROWSER_IDLE_SECONDS=60`).

1. Settings → Add-ons → Add-on Store → ⋮ → **Repositories**, add
   `https://github.com/Modokodorodo/INK-Birthday-Calendar`.
2. Install **INK Calendar**, start it, and find the generated admin password in
   its **Log** tab.
3. Point the display at `http://<ha-ip>:8000` (`set server` on the serial console).

The add-on lives in [ink_calendar/](ink_calendar/) (user docs, in Dutch:
[ink_calendar/DOCS.md](ink_calendar/DOCS.md)). Home Assistant does not build it:
[.github/workflows/addon.yml](.github/workflows/addon.yml) runs the tests and
publishes `ghcr.io/modokodorodo/ink-calendar-{amd64,aarch64}` from the `addon`
stage of the [Dockerfile](Dockerfile). **To release an update, raise `version` in
[ink_calendar/config.yaml](ink_calendar/config.yaml)** (and add a line to its
CHANGELOG.md) and push to `main`; Home Assistant then offers the update.

Integration ideas are listed in [ARCHITECTURE.md](ARCHITECTURE.md#future-integrations).
