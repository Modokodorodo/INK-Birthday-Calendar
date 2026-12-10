"""Environment-based configuration.

All runtime configuration comes from environment variables (optionally loaded
from a `.env` file in the repository root or backend directory). Nothing secret
is hardcoded: the session signing key is generated on first start and stored in
the data directory.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = BACKEND_DIR.parent


def _load_dotenv() -> None:
    """Minimal .env loader (KEY=VALUE lines). Real env vars take precedence."""
    for candidate in (REPO_DIR / ".env", BACKEND_DIR / ".env"):
        if not candidate.is_file():
            continue
        for raw in candidate.read_text().splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def _bool(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Config:
    data_dir: Path
    database_url: str
    secret_key: str
    admin_password: str | None
    auth_enabled: bool
    sample_data: bool
    frontend_dist: Path
    # Seconds without renders before Chromium is shut down (0 = keep it running).
    browser_idle_seconds: int = 120
    session_max_age: int = 60 * 60 * 24 * 30  # 30 days

    @property
    def backup_dir(self) -> Path:
        return self.data_dir / "backups"

    @property
    def render_cache_dir(self) -> Path:
        return self.data_dir / "render-cache"


def _secret_key(data_dir: Path) -> str:
    env = os.environ.get("INK_SECRET_KEY")
    if env:
        return env
    path = data_dir / "secret.key"
    if path.is_file():
        return path.read_text().strip()
    key = secrets.token_urlsafe(48)
    path.write_text(key)
    path.chmod(0o600)
    return key


@lru_cache
def get_config() -> Config:
    _load_dotenv()
    data_dir = Path(os.environ.get("INK_DATA_DIR", str(REPO_DIR / "data"))).resolve()
    data_dir.mkdir(parents=True, exist_ok=True)
    (data_dir / "backups").mkdir(exist_ok=True)
    (data_dir / "render-cache").mkdir(exist_ok=True)
    return Config(
        data_dir=data_dir,
        database_url=os.environ.get("INK_DATABASE_URL", f"sqlite:///{data_dir / 'ink.db'}"),
        secret_key=_secret_key(data_dir),
        admin_password=os.environ.get("INK_ADMIN_PASSWORD") or None,
        auth_enabled=_bool(os.environ.get("INK_AUTH_ENABLED"), True),
        sample_data=_bool(os.environ.get("INK_SAMPLE_DATA"), False),
        frontend_dist=Path(
            os.environ.get("INK_FRONTEND_DIST", str(REPO_DIR / "frontend" / "dist"))
        ).resolve(),
        browser_idle_seconds=int(os.environ.get("INK_BROWSER_IDLE_SECONDS", "120")),
    )
