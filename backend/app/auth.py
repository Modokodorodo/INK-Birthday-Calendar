"""Authentication: admin sessions and device tokens.

- Admin passwords are hashed with scrypt (stdlib, salted, constant-time compare).
- Admin sessions are signed, HTTP-only cookies (itsdangerous).
- Devices authenticate with a per-device bearer token; only its SHA-256 hash is
  stored, the token itself is shown once when the device is created.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets

from fastapi import Depends, HTTPException, Request, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import get_config
from .db import get_db
from .models import AdminUser, Device

log = logging.getLogger(__name__)

SESSION_COOKIE = "ink_session"
_SCRYPT = dict(n=2**14, r=8, p=1, dklen=32)


# --------------------------------------------------------------------------
# Passwords


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, **_SCRYPT)
    return "scrypt$" + base64.b64encode(salt).decode() + "$" + base64.b64encode(digest).decode()


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, salt_b64, digest_b64 = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = base64.b64decode(digest_b64)
        actual = hashlib.scrypt(password.encode(), salt=base64.b64decode(salt_b64), **_SCRYPT)
        return hmac.compare_digest(expected, actual)
    except (ValueError, TypeError):
        return False


def ensure_admin(db: Session) -> None:
    """Create the admin account on first start."""
    if db.scalar(select(AdminUser).limit(1)) is not None:
        return
    password = get_config().admin_password
    if not password:
        password = secrets.token_urlsafe(12)
        log.warning(
            "No INK_ADMIN_PASSWORD set. Generated admin password: %s "
            "(log in as 'admin' and change it under Instellingen)",
            password,
        )
    db.add(AdminUser(username="admin", password_hash=hash_password(password)))
    db.commit()


# --------------------------------------------------------------------------
# Sessions


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_config().secret_key, salt="ink-session")


def make_session_token(user: AdminUser) -> str:
    # Include a fingerprint of the password hash so changing the password
    # invalidates existing sessions.
    fp = hashlib.sha256(user.password_hash.encode()).hexdigest()[:12]
    return _serializer().dumps({"uid": user.id, "fp": fp})


def current_admin(request: Request, db: Session = Depends(get_db)) -> AdminUser | None:
    cfg = get_config()
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        try:
            data = _serializer().loads(token, max_age=cfg.session_max_age)
            user = db.get(AdminUser, data.get("uid"))
            if user and hashlib.sha256(user.password_hash.encode()).hexdigest()[:12] == data.get("fp"):
                return user
        except (BadSignature, SignatureExpired):
            pass
    if not cfg.auth_enabled:
        return db.scalar(select(AdminUser).limit(1))
    return None


def require_admin(user: AdminUser | None = Depends(current_admin)) -> AdminUser:
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Niet aangemeld")
    return user


# --------------------------------------------------------------------------
# Device tokens


def new_device_token() -> str:
    return "ink_" + secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def require_device(device_id: int, request: Request, db: Session = Depends(get_db)) -> Device:
    """Authenticate a device by `Authorization: Bearer <token>` (or ?token=)."""
    header = request.headers.get("authorization", "")
    token = header[7:].strip() if header.lower().startswith("bearer ") else None
    token = token or request.query_params.get("token")
    device = db.get(Device, device_id)
    if not token or device is None or not hmac.compare_digest(device.token_hash, hash_token(token)):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid device credentials")
    return device
