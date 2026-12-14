from __future__ import annotations

import math
from datetime import date, datetime

from fastapi import HTTPException
from sqlalchemy import Select, asc, desc, exists, func, or_, select, update
from sqlalchemy.orm import Session, aliased

from app.models.logs import AuditLog
from app.models.milestone import Milestone
from app.models.project import Project, ProjectMeta, ProjectTeamMember
from app.models.user import NeoStatsUser
from app.schemas.project import (
    LIFECYCLE_STATUSES,
    PROJECT_TYPES,
    ProjectCreateIn,
    ProjectDetailOut,
    ProjectDocumentsOut,
    ProjectFormOptionsOut,
    ProjectListItemOut,
    ProjectMetadataUpdateIn,
    ProjectMilestoneOut,
    ProjectPermissionsOut,
    ProjectSummaryOut,
    ProjectTeamMemberOut,
    ProjectTeamOut,
    RegionOptionOut,
    TeamUserOut,
    LifecycleCountOut,
)

GLOBAL_ROLES = frozenset({"Super Admin", "Admin", "AE"})
CREATE_ROLES = frozenset({"Super Admin", "Admin", "AE", "PM"})
EDIT_ANY_ROLES = frozenset({"Super Admin", "Admin", "AE"})

SORT_COLUMNS = {
    "name": Project.name,
    "client": Project.client,
    "startDate": Project.start_date,
    "endDate": Project.end_date,
    "updatedAt": Project.updated_at,
    "lifecycleStatus": Project.lifecycle_status,
}


def can_create_project(user: NeoStatsUser) -> bool:
    return user.role in CREATE_ROLES


def can_edit_project(user: NeoStatsUser, project: Project) -> bool:
    if user.role in EDIT_ANY_ROLES:
        return True
    if user.role == "PM" and (project.pm_id == user.id or project.ae_id == user.id):
        return True
    return False


def visible_projects_clause(user: NeoStatsUser):
    if user.role in GLOBAL_ROLES:
        return True
    roster = exists(
        select(ProjectTeamMember.id).where(
            ProjectTeamMember.project_id == Project.id,
            ProjectTeamMember.user_id == user.id,
        )
    )
    return or_(
        Project.ae_id == user.id,
        Project.pm_id == user.id,
        Project.tl_id == user.id,
        roster,
    )


def escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _team_user_out(user: NeoStatsUser | None) -> TeamUserOut | None:
    if user is None:
        return None
    return TeamUserOut.model_validate(user)


def _require_active_user(db: Session, user_id: int | None, label: str) -> NeoStatsUser | None:
    if user_id is None:
        return None
    user = db.get(NeoStatsUser, user_id)
    if not user:
        raise HTTPException(status_code=422, detail=f"{label} user not found")
    if user.employment_status == "deactivated":
        raise HTTPException(status_code=422, detail=f"{label} user is deactivated")
    return user


def _load_meta_options(db: Session) -> tuple[list[str], list[str], list[RegionOptionOut]]:
    meta = db.scalars(select(ProjectMeta).order_by(ProjectMeta.id).limit(1)).first()
    technical: list[str] = []
    microsoft: list[str] = []
    regions: list[RegionOptionOut] = []
    if meta:
        if isinstance(meta.technical_category, list):
            technical = [str(x) for x in meta.technical_category]
        if isinstance(meta.microsoft_category, list):
            microsoft = [str(x) for x in meta.microsoft_category]
        if isinstance(meta.region, list):
            for item in meta.region:
                if isinstance(item, dict) and item.get("name"):
                    countries = item.get("countries") or []
                    regions.append(
                        RegionOptionOut(
                            name=str(item["name"]),
                            countries=[str(c) for c in countries],
                        )
                    )
    return technical, microsoft, regions


def validate_category_region_country(
    db: Session,
    *,
    technical_category: str | None,
    microsoft_category: str | None,
    region: str | None,
    country: str | None,
) -> None:
    technical, microsoft, regions = _load_meta_options(db)
    if technical_category is not None and technical and technical_category not in technical:
        raise HTTPException(
            status_code=422,
            detail=f"technicalCategory must be one of: {', '.join(technical)}",
        )
    if microsoft_category is not None and microsoft and microsoft_category not in microsoft:
        raise HTTPException(
            status_code=422,
            detail=f"microsoftCategory must be one of: {', '.join(microsoft)}",
        )
    if region is not None:
        match = next((r for r in regions if r.name == region), None)
        if regions and match is None:
            raise HTTPException(
                status_code=422,
                detail=f"region must be one of: {', '.join(r.name for r in regions)}",
            )
        if country is not None and match and match.countries and country not in match.countries:
            raise HTTPException(
                status_code=422,
                detail=f"country must be one of: {', '.join(match.countries)}",
            )


def get_form_options(db: Session) -> ProjectFormOptionsOut:
    technical, microsoft, regions = _load_meta_options(db)
    return ProjectFormOptionsOut(
        projectTypes=list(PROJECT_TYPES),
        lifecycleStatuses=list(LIFECYCLE_STATUSES),
        technicalCategories=technical,
        microsoftCategories=microsoft,
        regions=regions,
    )


def _apply_list_filters(
    stmt: Select,
    user: NeoStatsUser,
    *,
    search: str | None,
    lifecycle_statuses: list[str] | None,
    project_type: str | None,
    client: str | None,
) -> Select:
    stmt = stmt.where(visible_projects_clause(user))
    if search:
        pattern = f"%{escape_like(search.strip())}%"
        stmt = stmt.where(
            or_(
                Project.name.ilike(pattern, escape="\\"),
                Project.client.ilike(pattern, escape="\\"),
            )
        )
    if lifecycle_statuses:
        stmt = stmt.where(Project.lifecycle_status.in_(lifecycle_statuses))
    if project_type:
        stmt = stmt.where(Project.project_type == project_type)
    if client:
        stmt = stmt.where(Project.client == client)
    return stmt


def list_projects(
    db: Session,
    user: NeoStatsUser,
    *,
    page: int = 1,
    page_size: int = 25,
    search: str | None = None,
    lifecycle_statuses: list[str] | None = None,
    project_type: str | None = None,
    client: str | None = None,
    sort_by: str = "name",
    sort_order: str = "asc",
) -> tuple[list[ProjectListItemOut], dict]:
    page = max(1, page)
    page_size = min(max(1, page_size), 100)
    sort_col = SORT_COLUMNS.get(sort_by, Project.name)
    order = asc(sort_col) if sort_order.lower() != "desc" else desc(sort_col)

    Ae = aliased(NeoStatsUser)
    Pm = aliased(NeoStatsUser)
    Tl = aliased(NeoStatsUser)

    base = (
        select(Project, Ae, Pm, Tl)
        .outerjoin(Ae, Project.ae_id == Ae.id)
        .outerjoin(Pm, Project.pm_id == Pm.id)
        .outerjoin(Tl, Project.tl_id == Tl.id)
    )
    base = _apply_list_filters(
        base,
        user,
        search=search,
        lifecycle_statuses=lifecycle_statuses,
        project_type=project_type,
        client=client,
    )

    count_base = _apply_list_filters(
        select(func.count()).select_from(Project),
        user,
        search=search,
        lifecycle_statuses=lifecycle_statuses,
        project_type=project_type,
        client=client,
    )
    total = int(db.scalar(count_base) or 0)
    page_count = max(1, math.ceil(total / page_size) if total else 1)
    if page > page_count:
        page = page_count

    rows = db.execute(
        base.order_by(order, Project.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()

    items = [
        ProjectListItemOut(
            id=project.id,
            documentId=project.document_id,
            name=project.name,
            client=project.client,
            projectType=project.project_type,
            lifecycleStatus=project.lifecycle_status,
            startDate=project.start_date,
            endDate=project.end_date,
            updatedAt=project.updated_at,
            team=ProjectTeamOut(
                AE=_team_user_out(ae),
                PM=_team_user_out(pm),
                TL=_team_user_out(tl),
            ),
        )
        for project, ae, pm, tl in rows
    ]
    meta = {
        "pagination": {
            "page": page,
            "pageSize": page_size,
            "pageCount": page_count,
            "total": total,
        }
    }
    return items, meta


def summarize_projects(db: Session, user: NeoStatsUser) -> ProjectSummaryOut:
    scope = visible_projects_clause(user)
    total = int(db.scalar(select(func.count()).select_from(Project).where(scope)) or 0)
    status_rows = db.execute(
        select(Project.lifecycle_status, func.count())
        .where(scope)
        .group_by(Project.lifecycle_status)
        .order_by(func.count().desc(), Project.lifecycle_status.asc())
    ).all()
    types = [
        row[0]
        for row in db.execute(
            select(Project.project_type)
            .where(scope, Project.project_type.is_not(None), Project.project_type != "")
            .distinct()
            .order_by(Project.project_type.asc())
        ).all()
    ]
    clients = [
        row[0]
        for row in db.execute(
            select(Project.client)
            .where(scope, Project.client.is_not(None), Project.client != "")
            .distinct()
            .order_by(Project.client.asc())
        ).all()
    ]
    return ProjectSummaryOut(
        total=total,
        byLifecycleStatus=[LifecycleCountOut(value=v, count=c) for v, c in status_rows],
        projectTypes=types,
        clients=clients,
    )


def get_visible_project(db: Session, user: NeoStatsUser, document_id: str) -> Project:
    project = db.scalars(
        select(Project).where(Project.document_id == document_id, visible_projects_clause(user))
    ).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


def serialize_detail(db: Session, user: NeoStatsUser, project: Project) -> ProjectDetailOut:
    ae = db.get(NeoStatsUser, project.ae_id) if project.ae_id else None
    pm = db.get(NeoStatsUser, project.pm_id) if project.pm_id else None
    tl = db.get(NeoStatsUser, project.tl_id) if project.tl_id else None

    member_rows = db.execute(
        select(ProjectTeamMember, NeoStatsUser)
        .outerjoin(NeoStatsUser, ProjectTeamMember.user_id == NeoStatsUser.id)
        .where(ProjectTeamMember.project_id == project.id)
        .order_by(ProjectTeamMember.position.asc(), ProjectTeamMember.id.asc())
    ).all()
    milestones = db.scalars(
        select(Milestone)
        .where(Milestone.project_id == project.id)
        .order_by(Milestone.start_date.asc().nulls_last(), Milestone.id.asc())
    ).all()

    return ProjectDetailOut(
        id=project.id,
        documentId=project.document_id,
        name=project.name,
        client=project.client,
        projectType=project.project_type,
        lifecycleStatus=project.lifecycle_status,
        startDate=project.start_date,
        endDate=project.end_date,
        updatedAt=project.updated_at,
        team=ProjectTeamOut(AE=_team_user_out(ae), PM=_team_user_out(pm), TL=_team_user_out(tl)),
        description=project.description,
        technicalCategory=project.technical_category,
        microsoftCategory=project.microsoft_category,
        region=project.region,
        country=project.country,
        documents=ProjectDocumentsOut(
            sow=project.sow,
            nda=project.nda,
            project_plan=project.project_plan,
            estimate=project.estimate,
            project_kick_off=project.project_kick_off,
            brd_document=project.brd_document,
            hld_document=project.hld_document,
            mci_customer_consent=project.mci_customer_consent,
            sharepointDocuments=project.sharepoint_documents,
        ),
        teamMembers=[
            ProjectTeamMemberOut(
                id=member.id,
                capacity=member.capacity,
                allocationStart=member.allocation_start,
                allocationEnd=member.allocation_end,
                user=_team_user_out(member_user),
            )
            for member, member_user in member_rows
        ],
        milestones=[
            ProjectMilestoneOut(
                id=m.id,
                documentId=m.document_id,
                name=m.name,
                description=m.description,
                milestoneStatus=m.milestone_status,
                startDate=m.start_date,
                dueDate=m.due_date,
                revisedDate=m.revised_date,
            )
            for m in milestones
        ],
        version=project.version,
        createdAt=project.created_at,
        permissions=ProjectPermissionsOut(canEdit=can_edit_project(user, project)),
    )


def create_project(db: Session, user: NeoStatsUser, payload: ProjectCreateIn) -> ProjectDetailOut:
    if not can_create_project(user):
        raise HTTPException(status_code=403, detail="Your role cannot create projects")

    validate_category_region_country(
        db,
        technical_category=payload.technicalCategory,
        microsoft_category=payload.microsoftCategory,
        region=payload.region,
        country=payload.country,
    )

    ae_id = payload.ae
    pm_id = payload.pm
    tl_id = payload.tl
    if user.role == "AE":
        ae_id = user.id
    elif user.role == "PM":
        pm_id = user.id
    if ae_id is None:
        raise HTTPException(status_code=422, detail="ae is required")

    _require_active_user(db, ae_id, "AE")
    _require_active_user(db, pm_id, "PM")
    _require_active_user(db, tl_id, "TL")

    project = Project(
        name=payload.name,
        description=payload.description,
        client=payload.client,
        project_type=payload.projectType,
        technical_category=payload.technicalCategory,
        microsoft_category=payload.microsoftCategory,
        region=payload.region,
        country=payload.country,
        lifecycle_status=payload.lifecycleStatus,
        start_date=payload.startDate,
        end_date=payload.endDate,
        ae_id=ae_id,
        pm_id=pm_id,
        tl_id=tl_id,
        version=1,
        created_by_id=user.id,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return serialize_detail(db, user, project)


def _audit(
    db: Session,
    *,
    project: Project,
    user: NeoStatsUser,
    field: str,
    old: object,
    new: object,
) -> None:
    if old == new:
        return
    db.add(
        AuditLog(
            project_id=project.id,
            changed_by_id=user.id,
            field_changed=field,
            previous_value=None if old is None else str(old),
            new_value=None if new is None else str(new),
            time_stamp=datetime.utcnow(),
        )
    )


def update_project_metadata(
    db: Session,
    user: NeoStatsUser,
    document_id: str,
    payload: ProjectMetadataUpdateIn,
) -> ProjectDetailOut:
    project = get_visible_project(db, user, document_id)
    if not can_edit_project(user, project):
        raise HTTPException(status_code=403, detail="Your role cannot edit this project")

    if payload.version != project.version:
        raise HTTPException(
            status_code=409,
            detail="Project was modified by someone else; reload and try again",
        )

    fields = payload.model_dump(exclude_unset=True)
    fields.pop("version", None)

    if not fields:
        return serialize_detail(db, user, project)

    start = fields.get("startDate", project.start_date)
    end = fields.get("endDate", project.end_date)
    if isinstance(start, date) and isinstance(end, date) and end < start:
        raise HTTPException(status_code=422, detail="endDate must be on or after startDate")

    validate_category_region_country(
        db,
        technical_category=fields.get("technicalCategory", project.technical_category),
        microsoft_category=fields.get("microsoftCategory", project.microsoft_category),
        region=fields.get("region", project.region),
        country=fields.get("country", project.country),
    )

    mapping = {
        "name": "name",
        "client": "client",
        "projectType": "project_type",
        "technicalCategory": "technical_category",
        "microsoftCategory": "microsoft_category",
        "region": "region",
        "country": "country",
        "lifecycleStatus": "lifecycle_status",
        "startDate": "start_date",
        "endDate": "end_date",
        "description": "description",
    }

    values: dict = {"version": project.version + 1}
    for api_name, column in mapping.items():
        if api_name not in fields:
            continue
        old = getattr(project, column)
        new = fields[api_name]
        values[column] = new
        _audit(db, project=project, user=user, field=column, old=old, new=new)

    result = db.execute(
        update(Project)
        .where(Project.id == project.id, Project.version == payload.version)
        .values(**values)
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Project was modified by someone else; reload and try again",
        )
    db.commit()
    project = get_visible_project(db, user, document_id)
    return serialize_detail(db, user, project)
