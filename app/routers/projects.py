from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import get_current_user
from app.models.user import NeoStatsUser
from app.schemas.common import DataEnvelope
from app.schemas.project import (
    ProjectCreateBody,
    ProjectDetailOut,
    ProjectFormOptionsOut,
    ProjectMetadataUpdateBody,
    ProjectSummaryOut,
)
from app.services import projects as project_service

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=dict)
def list_projects(
    page: int = Query(1, ge=1),
    pageSize: int = Query(25, ge=1, le=100),
    search: str | None = None,
    lifecycleStatus: list[str] | None = Query(default=None),
    projectType: str | None = None,
    client: str | None = None,
    sortBy: str = Query("name"),
    sortOrder: str = Query("asc"),
    user: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items, meta = project_service.list_projects(
        db,
        user,
        page=page,
        page_size=pageSize,
        search=search,
        lifecycle_statuses=lifecycleStatus,
        project_type=projectType,
        client=client,
        sort_by=sortBy,
        sort_order=sortOrder,
    )
    return {"data": items, "meta": meta}


@router.get("/summary", response_model=DataEnvelope[ProjectSummaryOut])
def project_summary(
    user: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"data": project_service.summarize_projects(db, user)}


@router.get("/form-options", response_model=DataEnvelope[ProjectFormOptionsOut])
def form_options(
    user: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"data": project_service.get_form_options(db)}


@router.post("", response_model=DataEnvelope[ProjectDetailOut], status_code=status.HTTP_201_CREATED)
def create_project(
    body: ProjectCreateBody,
    user: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"data": project_service.create_project(db, user, body.data)}


@router.get("/{document_id}", response_model=DataEnvelope[ProjectDetailOut])
def get_project(
    document_id: str,
    user: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = project_service.get_visible_project(db, user, document_id)
    return {"data": project_service.serialize_detail(db, user, project)}


@router.put("/{document_id}/metadata", response_model=DataEnvelope[ProjectDetailOut])
def update_metadata(
    document_id: str,
    body: ProjectMetadataUpdateBody,
    user: NeoStatsUser = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "data": project_service.update_project_metadata(db, user, document_id, body.data)
    }
