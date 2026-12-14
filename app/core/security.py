import hashlib
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Response

from app.core.config import get_settings

JWT_ALGORITHM = "HS256"
ACCESS_COOKIE_NAME = "access_token"
REFRESH_COOKIE_NAME = "refresh_token"


def hash_password(password: str) -> str:
    """Hash a plaintext password with bcrypt."""
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


_DUMMY_PASSWORD_HASH = hash_password("dummy-constant-time-check-password")


def verify_password_constant_time(password: str, password_hash: str | None) -> bool:
    """Run bcrypt verification even when password_hash is None to mitigate timing enumeration."""
    if not password_hash:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        return False
    return verify_password(password, password_hash)


def hash_token(token: str) -> str:
    """Return a SHA-256 hex digest of a raw token for safe DB storage."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(user_document_id: str) -> str:
    """Create a short-lived HS256 JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_document_id,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_access_ttl_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret_key, algorithm=JWT_ALGORITHM)


def create_refresh_token(user_document_id: str) -> tuple[str, datetime]:
    """Create a longer-lived HS256 JWT refresh token and return (token, expires_at)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(days=settings.jwt_refresh_ttl_days)
    payload = {
        "sub": user_document_id,
        "type": "refresh",
        "jti": uuid.uuid4().hex,
        "iat": now,
        "exp": expires_at,
    }
    token = jwt.encode(payload, settings.jwt_secret_key, algorithm=JWT_ALGORITHM)
    return token, expires_at


def decode_token(token: str, *, expected_type: str) -> dict:
    """Decode and validate an HS256 JWT and verify its `type` claim."""
    settings = get_settings()
    payload = jwt.decode(
        token,
        settings.jwt_secret_key,
        algorithms=[JWT_ALGORITHM],
        options={"require": ["sub", "exp", "iat", "type"]},
    )
    if payload.get("type") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


def set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    """Attach HttpOnly access and refresh cookies to the HTTP response."""
    settings = get_settings()
    common = {
        "httponly": True,
        "secure": settings.is_cookie_secure,
        "samesite": settings.cookie_samesite,
    }
    if settings.cookie_domain:
        common["domain"] = settings.cookie_domain

    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=access_token,
        max_age=settings.jwt_access_ttl_minutes * 60,
        path="/",
        **common,
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.jwt_refresh_ttl_days * 24 * 60 * 60,
        path="/auth",
        **common,
    )


def clear_auth_cookies(response: Response) -> None:
    """Clear both HttpOnly auth cookies from the browser."""
    settings = get_settings()
    common = {
        "httponly": True,
        "secure": settings.is_cookie_secure,
        "samesite": settings.cookie_samesite,
    }
    if settings.cookie_domain:
        common["domain"] = settings.cookie_domain

    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/", **common)
    response.delete_cookie(key=REFRESH_COOKIE_NAME, path="/auth", **common)
