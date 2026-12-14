from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import (
    REFRESH_COOKIE_NAME,
    clear_auth_cookies,
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    hash_token,
    set_auth_cookies,
    verify_password_constant_time,
)
from app.models.auth import RefreshToken
from app.models.user import NeoStatsUser
from app.schemas.common import DataEnvelope
from app.schemas.user import LoginIn, SetPasswordIn, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_session_cookies(response: Response, user: NeoStatsUser, db: Session) -> None:
    access_token = create_access_token(user.document_id)
    refresh_token, expires_at = create_refresh_token(user.document_id)
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
        )
    )
    db.commit()
    set_auth_cookies(response, access_token, refresh_token)


@router.post("/login", response_model=DataEnvelope[UserOut])
def login(payload: LoginIn, response: Response, db: Session = Depends(get_db)):
    """Authenticate with email + password and set HttpOnly JWT cookies."""
    email = payload.email.lower()
    user = db.scalars(select(NeoStatsUser).where(NeoStatsUser.email == email)).first()
    password_ok = verify_password_constant_time(
        payload.password,
        user.password_hash if user else None,
    )
    if not user or not password_ok:
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if user.employment_status == "deactivated":
        raise HTTPException(status_code=403, detail="This account has been deactivated")

    _issue_session_cookies(response, user, db)
    return {"data": user}


@router.post("/set-password", response_model=DataEnvelope[UserOut])
def set_password(payload: SetPasswordIn, response: Response, db: Session = Depends(get_db)):
    """Allow first-time password setup strictly for active users with NULL password_hash."""
    email = payload.email.lower()
    user = db.scalars(select(NeoStatsUser).where(NeoStatsUser.email == email)).first()
    if not user or user.password_hash is not None:
        raise HTTPException(
            status_code=400,
            detail="Password setup is not available for this account. Contact an administrator if you need a reset.",
        )
    if user.employment_status == "deactivated":
        raise HTTPException(status_code=403, detail="This account has been deactivated")

    new_hash = hash_password(payload.password)
    result = db.execute(
        update(NeoStatsUser)
        .where(NeoStatsUser.id == user.id, NeoStatsUser.password_hash.is_(None))
        .values(password_hash=new_hash)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Password setup is not available for this account. Contact an administrator if you need a reset.",
        )

    db.refresh(user)
    _issue_session_cookies(response, user, db)
    return {"data": user}


@router.post("/refresh", response_model=DataEnvelope[UserOut])
def refresh(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    """Rotate the HttpOnly refresh token and issue a fresh access token cookie."""
    if not refresh_token:
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Missing refresh token")

    try:
        claims = decode_token(refresh_token, expected_type="refresh")
    except jwt.PyJWTError:
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Invalid or expired refresh token")

    token_hash = hash_token(refresh_token)
    stored = db.scalars(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash)
    ).first()
    now = datetime.now(timezone.utc)

    if not stored:
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Refresh token not recognized")

    # Reuse detection: if a previously revoked refresh token is presented again,
    # revoke all active refresh tokens for this user.
    if stored.revoked_at is not None:
        db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == stored.user_id, RefreshToken.revoked_at.is_(None))
            .values(revoked_at=now)
        )
        db.commit()
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")

    if stored.expires_at <= now:
        stored.revoked_at = now
        db.commit()
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Refresh token expired")

    user = db.scalars(
        select(NeoStatsUser).where(
            NeoStatsUser.id == stored.user_id,
            NeoStatsUser.document_id == claims["sub"],
        )
    ).first()
    if not user:
        clear_auth_cookies(response)
        raise HTTPException(status_code=401, detail="Unknown session user")
    if user.employment_status == "deactivated":
        stored.revoked_at = now
        db.commit()
        clear_auth_cookies(response)
        raise HTTPException(status_code=403, detail="This account has been deactivated")

    # Rotate: revoke the presented refresh token and issue a new pair.
    stored.revoked_at = now
    _issue_session_cookies(response, user, db)
    return {"data": user}


@router.post("/logout")
def logout(
    response: Response,
    refresh_token: str | None = Cookie(default=None, alias=REFRESH_COOKIE_NAME),
    db: Session = Depends(get_db),
):
    """Revoke the current refresh token (if present) and clear auth cookies."""
    if refresh_token:
        token_hash = hash_token(refresh_token)
        stored = db.scalars(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.revoked_at.is_(None),
            )
        ).first()
        if stored:
            stored.revoked_at = datetime.now(timezone.utc)
            db.commit()

    clear_auth_cookies(response)
    return {"data": {"ok": True}}
