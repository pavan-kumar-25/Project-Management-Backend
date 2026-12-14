from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import NeoStatsUser
from app.schemas.common import DataEnvelope, ListEnvelope
from app.schemas.user import (
    UserCreateBody,
    UserDeactivateBody,
    UserOut,
    UserRoleUpdateBody,
)
from app.services import users as user_service

router = APIRouter(prefix="/neo-stats-users", tags=["users"])


@router.get("/me", response_model=DataEnvelope[UserOut])
def me(user: NeoStatsUser = Depends(get_current_user)):
    return {"data": user}


@router.get("", response_model=ListEnvelope[UserOut])
def list_users(
    page: int = Query(1, ge=1),
    pageSize: int = Query(50, ge=1, le=200),
    search: str | None = None,
    employmentStatus: str | None = None,
    role: str | None = None,
    _: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows, meta = user_service.list_users(
        db,
        page=page,
        page_size=pageSize,
        search=search,
        employment_status=employmentStatus,
        role=role,
    )
    return {"data": rows, "meta": meta}


@router.post("", response_model=DataEnvelope[UserOut], status_code=status.HTTP_201_CREATED)
def create_user(
    body: UserCreateBody,
    actor: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = user_service.create_user(db, actor=actor, payload=body.data)
    return {"data": user}


@router.patch("/{document_id}/role", response_model=DataEnvelope[UserOut])
def update_user_role(
    document_id: str,
    body: UserRoleUpdateBody,
    actor: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = user_service.update_user_role(
        db,
        actor=actor,
        document_id=document_id,
        new_role=body.data.role,
    )
    return {"data": user}


@router.post("/{document_id}/deactivate", response_model=DataEnvelope[UserOut])
def deactivate_user(
    document_id: str,
    body: UserDeactivateBody | None = None,
    actor: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    reason = body.data.reason if body else None
    user = user_service.deactivate_user(
        db,
        actor=actor,
        document_id=document_id,
        reason=reason,
    )
    return {"data": user}


@router.post("/{document_id}/reactivate", response_model=DataEnvelope[UserOut])
def reactivate_user(
    document_id: str,
    actor: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    user = user_service.reactivate_user(
        db,
        actor=actor,
        document_id=document_id,
    )
    return {"data": user}
