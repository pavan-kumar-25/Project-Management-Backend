from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LifecycleStatus = Literal[
    "Not Started",
    "On Hold",
    "In Progress",
    "Delayed",
    "Completed",
    "Cancelled",
]

PROJECT_TYPES = ("Internal", "POC", "Production", "DEMO")
LIFECYCLE_STATUSES: tuple[LifecycleStatus, ...] = (
    "Not Started",
    "On Hold",
    "In Progress",
    "Delayed",
    "Completed",
    "Cancelled",
)


class TeamUserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    documentId: str = Field(validation_alias="document_id")
    username: str
    email: str
    fullName: str | None = Field(default=None, validation_alias="full_name")


class ProjectTeamOut(BaseModel):
    AE: TeamUserOut | None = None
    PM: TeamUserOut | None = None
    TL: TeamUserOut | None = None


class ProjectListItemOut(BaseModel):
    id: int
    documentId: str
    name: str | None = None
    client: str | None = None
    projectType: str | None = None
    lifecycleStatus: str
    startDate: date | None = None
    endDate: date | None = None
    updatedAt: datetime | None = None
    team: ProjectTeamOut


class ProjectDocumentsOut(BaseModel):
    sow: str | None = None
    nda: str | None = None
    project_plan: str | None = None
    estimate: str | None = None
    project_kick_off: str | None = None
    brd_document: str | None = None
    hld_document: str | None = None
    mci_customer_consent: str | None = None
    sharepointDocuments: dict | list | None = None


class ProjectTeamMemberOut(BaseModel):
    id: int
    capacity: int | None = None
    allocationStart: date | None = None
    allocationEnd: date | None = None
    user: TeamUserOut | None = None


class ProjectMilestoneOut(BaseModel):
    id: int
    documentId: str
    name: str | None = None
    description: str | None = None
    milestoneStatus: str | None = None
    startDate: date | None = None
    dueDate: date | None = None
    revisedDate: date | None = None


class ProjectPermissionsOut(BaseModel):
    canEdit: bool


class ProjectDetailOut(ProjectListItemOut):
    description: str | None = None
    technicalCategory: str | None = None
    microsoftCategory: str | None = None
    region: str | None = None
    country: str | None = None
    documents: ProjectDocumentsOut
    teamMembers: list[ProjectTeamMemberOut] = []
    milestones: list[ProjectMilestoneOut] = []
    version: int
    createdAt: datetime | None = None
    permissions: ProjectPermissionsOut


class ProjectCreateIn(BaseModel):
    name: str
    client: str
    projectType: str
    technicalCategory: str
    microsoftCategory: str
    region: str
    country: str
    lifecycleStatus: LifecycleStatus
    startDate: date
    endDate: date
    description: str | None = None
    ae: int | None = None
    pm: int | None = None
    tl: int | None = None

    @field_validator(
        "name",
        "client",
        "projectType",
        "technicalCategory",
        "microsoftCategory",
        "region",
        "country",
    )
    @classmethod
    def non_empty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned

    @field_validator("projectType")
    @classmethod
    def validate_project_type(cls, value: str) -> str:
        if value not in PROJECT_TYPES:
            raise ValueError(f"must be one of: {', '.join(PROJECT_TYPES)}")
        return value

    @model_validator(mode="after")
    def validate_dates(self) -> "ProjectCreateIn":
        if self.endDate < self.startDate:
            raise ValueError("endDate must be on or after startDate")
        return self


class ProjectCreateBody(BaseModel):
    data: ProjectCreateIn


class ProjectMetadataUpdateIn(BaseModel):
    version: int
    name: str | None = None
    client: str | None = None
    projectType: str | None = None
    technicalCategory: str | None = None
    microsoftCategory: str | None = None
    region: str | None = None
    country: str | None = None
    lifecycleStatus: LifecycleStatus | None = None
    startDate: date | None = None
    endDate: date | None = None
    description: str | None = None

    @field_validator(
        "name",
        "client",
        "projectType",
        "technicalCategory",
        "microsoftCategory",
        "region",
        "country",
    )
    @classmethod
    def strip_required_strings(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be empty")
        return cleaned

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @field_validator("projectType")
    @classmethod
    def validate_project_type(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if value not in PROJECT_TYPES:
            raise ValueError(f"must be one of: {', '.join(PROJECT_TYPES)}")
        return value


class ProjectMetadataUpdateBody(BaseModel):
    data: ProjectMetadataUpdateIn


class LifecycleCountOut(BaseModel):
    value: str
    count: int


class ProjectSummaryOut(BaseModel):
    total: int
    byLifecycleStatus: list[LifecycleCountOut]
    projectTypes: list[str]
    clients: list[str]


class RegionOptionOut(BaseModel):
    name: str
    countries: list[str] = []


class ProjectFormOptionsOut(BaseModel):
    projectTypes: list[str]
    lifecycleStatuses: list[str]
    technicalCategories: list[str]
    microsoftCategories: list[str]
    regions: list[RegionOptionOut]
