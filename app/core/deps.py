import jwt
from fastapi import Cookie, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import ACCESS_COOKIE_NAME, decode_token
from app.models.user import NeoStatsUser


def get_current_user(
    access_token: str | None = Cookie(default=None, alias=ACCESS_COOKIE_NAME),
    db: Session = Depends(get_db),
) -> NeoStatsUser:
    """Resolve the authenticated user from the HttpOnly JWT access_token cookie."""
    if not access_token:
        raise HTTPException(status_code=401, detail="Missing authentication token")

    try:
        claims = decode_token(access_token, expected_type="access")
    except jwt.PyJWTError:
        raise HTTPException(status_code=401, detail="Invalid or expired authentication token")

    user = db.scalars(
        select(NeoStatsUser).where(NeoStatsUser.document_id == claims["sub"])
    ).first()
    if not user:
        raise HTTPException(status_code=401, detail="Unknown session user")
    if user.employment_status == "deactivated":
        raise HTTPException(status_code=403, detail="This account has been deactivated")
    return user
