import math
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import func, or_, select, update
from sqlalchemy.orm import Session

from app.models.auth import RefreshToken
from app.models.user import NeoStatsUser
from app.schemas.common import ListMeta, Pagination
from app.schemas.user import UserCreateIn

USER_MANAGER_ROLES = {"HR", "Admin", "Super Admin"}


def _require_user_manager(actor: NeoStatsUser) -> None:
    if actor.role not in USER_MANAGER_ROLES:
        raise HTTPException(
            status_code=403,
            detail="Only HR, Admin, or Super Admin can manage users",
        )


def _get_user_by_document_id(db: Session, document_id: str) -> NeoStatsUser:
    user = db.scalars(
        select(NeoStatsUser).where(NeoStatsUser.document_id == document_id)
    ).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user


def _clean_optional(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


def list_users(
    db: Session,
    *,
    page: int = 1,
    page_size: int = 50,
    search: str | None = None,
    employment_status: str | None = None,
    role: str | None = None,
) -> tuple[list[NeoStatsUser], ListMeta]:
    stmt = select(NeoStatsUser)

    if employment_status:
        status_lower = employment_status.strip().lower()
        if status_lower == "active":
            stmt = stmt.where(
                or_(
                    NeoStatsUser.employment_status.is_(None),
                    NeoStatsUser.employment_status != "deactivated",
                )
            )
        else:
            stmt = stmt.where(NeoStatsUser.employment_status == status_lower)

    if role:
        stmt = stmt.where(NeoStatsUser.role == role.strip())

    if search and search.strip():
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                NeoStatsUser.full_name.ilike(pattern),
                NeoStatsUser.username.ilike(pattern),
                NeoStatsUser.email.ilike(pattern),
                NeoStatsUser.emp_id.ilike(pattern),
            )
        )

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    page_count = max(1, math.ceil(total / page_size)) if total else 1
    offset = (page - 1) * page_size

    rows = list(
        db.scalars(
            stmt.order_by(
                func.lower(func.coalesce(NeoStatsUser.full_name, NeoStatsUser.email)),
                NeoStatsUser.id,
            )
            .offset(offset)
            .limit(page_size)
        ).all()
    )

    meta = ListMeta(
        pagination=Pagination(
            page=page,
            pageSize=page_size,
            pageCount=page_count,
            total=total,
        )
    )
    return rows, meta


def create_user(
    db: Session,
    *,
    actor: NeoStatsUser,
    payload: UserCreateIn,
) -> NeoStatsUser:
    _require_user_manager(actor)

    if payload.role == "Super Admin" and actor.role != "Super Admin":
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin can create a Super Admin user",
        )

    email = payload.email.lower()
    existing = db.scalars(
        select(NeoStatsUser).where(NeoStatsUser.email == email)
    ).first()
    if existing:
        raise HTTPException(
            status_code=409,
            detail="A user with this email already exists",
        )

    username = _clean_optional(payload.username) or email.split("@", 1)[0]
    user = NeoStatsUser(
        email=email,
        username=username,
        full_name=payload.fullName.strip(),
        role=payload.role,
        designation=_clean_optional(payload.designation),
        emp_id=_clean_optional(payload.emp_id),
        company=_clean_optional(payload.company),
        employment_type=_clean_optional(payload.employmentType),
        employment_status="active",
        password_hash=None,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def update_user_role(
    db: Session,
    *,
    actor: NeoStatsUser,
    document_id: str,
    new_role: str,
) -> NeoStatsUser:
    if actor.role != "Super Admin":
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin can change user roles",
        )

    target = _get_user_by_document_id(db, document_id)
    if target.id == actor.id and new_role != "Super Admin":
        raise HTTPException(
            status_code=400,
            detail="You cannot remove your own Super Admin role",
        )

    target.role = new_role
    db.commit()
    db.refresh(target)
    return target


def deactivate_user(
    db: Session,
    *,
    actor: NeoStatsUser,
    document_id: str,
    reason: str | None = None,
) -> NeoStatsUser:
    _require_user_manager(actor)

    target = _get_user_by_document_id(db, document_id)
    if target.id == actor.id:
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own account",
        )
    if target.role == "Super Admin" and actor.role != "Super Admin":
        raise HTTPException(
            status_code=403,
            detail="Only Super Admin can deactivate a Super Admin account",
        )

    now = datetime.now(timezone.utc)
    target.employment_status = "deactivated"
    target.deactivated_at = now
    target.deactivated_by_id = actor.id
    target.deactivation_reason = _clean_optional(reason)

    # Revoke all active refresh tokens immediately so the user cannot refresh their session.
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == target.id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=now)
    )
    db.commit()
    db.refresh(target)
    return target


def reactivate_user(
    db: Session,
    *,
    actor: NeoStatsUser,
    document_id: str,
) -> NeoStatsUser:
    _require_user_manager(actor)

    target = _get_user_by_document_id(db, document_id)
    target.employment_status = "active"
    target.deactivated_at = None
    target.deactivated_by_id = None
    target.deactivation_reason = None
    db.commit()
    db.refresh(target)
    return target
