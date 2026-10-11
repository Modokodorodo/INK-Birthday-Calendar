"""Admin login/logout and password management."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..auth import (
    SESSION_COOKIE,
    current_admin,
    hash_password,
    make_session_token,
    require_admin,
    verify_password,
)
from ..config import get_config
from ..db import get_db
from ..models import AdminUser
from ..schemas import LoginIn, PasswordChangeIn

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_cookie(response: Response, user: AdminUser) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        make_session_token(user),
        max_age=get_config().session_max_age,
        httponly=True,
        samesite="lax",
    )


@router.post("/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(AdminUser).where(AdminUser.username == body.username.strip().lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Onjuiste gebruikersnaam of wachtwoord")
    _set_cookie(response, user)
    return {"username": user.username}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE)
    return {"ok": True}


@router.get("/me")
def me(user: AdminUser | None = Depends(current_admin)):
    return {
        "authenticated": user is not None,
        "username": user.username if user else None,
        "auth_enabled": get_config().auth_enabled,
    }


@router.post("/password")
def change_password(
    body: PasswordChangeIn,
    response: Response,
    user: AdminUser = Depends(require_admin),
    db: Session = Depends(get_db),
):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Het huidige wachtwoord klopt niet")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    _set_cookie(response, user)  # existing sessions are invalidated, keep this one
    return {"ok": True}
